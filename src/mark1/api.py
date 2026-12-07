"""Development API for the synthetic-only M1 extraction slice."""

from __future__ import annotations

import base64
import binascii
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .cbc import extract_cbc_report
from .interpretation import CbcInterpretation, PatientContext, interpret_cbc
from .indian_cbc.extraction import extract_indian_cbc_pdf_bytes
from .pdf_extraction import PdfTextExtractionError, extract_cbc_report_from_pdf_bytes
from .schema import LabReport
from .validation import ReportValidationError


STATIC_DIRECTORY = Path(__file__).parent / "static"
MAX_SYNTHETIC_PDF_BYTES = 20 * 1024 * 1024
MAX_SYNTHETIC_PDF_BASE64_CHARACTERS = 4 * ((MAX_SYNTHETIC_PDF_BYTES + 2) // 3)
# Room for the JSON keys, the file name and the patient context around the PDF.
MAX_REQUEST_BODY_BYTES = MAX_SYNTHETIC_PDF_BASE64_CHARACTERS + 64 * 1024


class SyntheticCbcExtractionRequest(BaseModel):
    """A synthetic plaintext report matching the documented M1 layout."""

    report_text: str = Field(min_length=1)


class SyntheticCbcPdfExtractionRequest(BaseModel):
    """A synthetic, text-based PDF sent as base64 and never stored by the API."""

    file_name: str = Field(min_length=1, max_length=255)
    pdf_base64: str = Field(min_length=1, max_length=MAX_SYNTHETIC_PDF_BASE64_CHARACTERS)


class SyntheticCbcAnalysisRequest(SyntheticCbcExtractionRequest):
    """Synthetic text plus the context the user chose; nothing is read from the report."""

    context: PatientContext = Field(default_factory=PatientContext)


class CbcPdfAnalysisRequest(SyntheticCbcPdfExtractionRequest):
    """One PDF upload that is both extracted and explained in a single request."""

    layout: Literal["synthetic", "indian"] = "synthetic"
    context: PatientContext = Field(default_factory=PatientContext)


class LabExtractionResponse(LabReport):
    """The shared ``LabReport`` plus the extraction-only notice; no clinical inference."""

    interpretation_available: bool = False
    limitation: str = (
        "Synthetic CBC extraction only. This response is not a medical "
        "interpretation, diagnosis, or urgency assessment."
    )


class CbcAnalysisResponse(BaseModel):
    """The extracted report and its explanation, from one upload."""

    report: LabExtractionResponse
    interpretation: CbcInterpretation


app = FastAPI(
    title="Mark 1",
    version="0.1.0",
    description=(
        "Development-only API for synthetic CBC extraction. Do not upload "
        "real patient documents or use this API for medical decisions."
    ),
)
app.mount("/static", StaticFiles(directory=STATIC_DIRECTORY), name="static")

# Privacy rule for this module: never log a request body, a decoded PDF, or
# text extracted from a report. Errors returned to the client must not echo
# the submitted content either.


@app.middleware("http")
async def reject_oversized_bodies(request: Request, call_next):
    """Refuse a declared oversized body before it is read or parsed as JSON."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > MAX_REQUEST_BODY_BYTES:
        return JSONResponse(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            content={"detail": {"message": "The request exceeds the 20 MB demo limit.", "action": "Use a smaller synthetic, text-based PDF."}},
        )
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error_without_input(request: Request, error: RequestValidationError) -> JSONResponse:
    """Report which field failed without echoing the submitted value back."""
    errors = [{"loc": item.get("loc"), "type": item.get("type"), "msg": item.get("msg")} for item in error.errors()]
    too_large = any(item["type"] == "string_too_long" and item["loc"][-1] == "pdf_base64" for item in errors)
    return JSONResponse(
        status_code=status.HTTP_413_CONTENT_TOO_LARGE if too_large else status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": errors},
    )


def _to_response(report: LabReport) -> LabExtractionResponse:
    return LabExtractionResponse.model_validate(report.model_dump())


def _analysis(report: LabReport, context: PatientContext) -> CbcAnalysisResponse:
    return CbcAnalysisResponse(report=_to_response(report), interpretation=interpret_cbc(report, context))


def _pdf_report(request: SyntheticCbcPdfExtractionRequest) -> LabReport:
    try:
        return extract_cbc_report_from_pdf_bytes(_pdf_bytes(request))
    except (PdfTextExtractionError, ReportValidationError) as error:
        raise _request_error(str(error), "Use the documented synthetic CBC PDF format; do not use real patient data.") from error


def _pdf_bytes(request: SyntheticCbcPdfExtractionRequest) -> bytes:
    if Path(request.file_name).suffix.lower() != ".pdf":
        raise _request_error("Only PDF files are supported by this endpoint.", "Use a synthetic, text-based PDF matching the documented CBC format.")
    if len(request.pdf_base64) > MAX_SYNTHETIC_PDF_BASE64_CHARACTERS:
        raise _request_error("The encoded PDF exceeds the 20 MB demo limit.", "Use a smaller synthetic, text-based PDF.", status.HTTP_413_CONTENT_TOO_LARGE)
    try:
        pdf_bytes = base64.b64decode(request.pdf_base64, validate=True)
    except (binascii.Error, ValueError) as error:
        raise _request_error("The supplied PDF content is not valid base64.", "Select a valid synthetic PDF and try again.") from error
    if len(pdf_bytes) > MAX_SYNTHETIC_PDF_BYTES:
        raise _request_error("The decoded PDF exceeds the 20 MB demo limit.", "Use a smaller synthetic, text-based PDF.", status.HTTP_413_CONTENT_TOO_LARGE)
    return pdf_bytes


def _indian_cbc_report(request: SyntheticCbcPdfExtractionRequest) -> LabReport:
    try:
        return extract_indian_cbc_pdf_bytes(_pdf_bytes(request))
    except (PdfTextExtractionError, ReportValidationError) as error:
        raise _request_error(str(error), "Use a supported synthetic Indian CBC text-PDF; do not use real patient data.") from error


def _request_error(message: str, action: str, status_code: int = status.HTTP_422_UNPROCESSABLE_CONTENT) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"message": message, "action": action})


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return a non-clinical liveness signal for local development."""
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def demo_interface() -> FileResponse:
    """Serve the local, synthetic-data-only demonstration interface."""
    return FileResponse(STATIC_DIRECTORY / "index.html")


@app.post(
    "/v1/synthetic/cbc/extractions",
    response_model=LabExtractionResponse,
    status_code=status.HTTP_200_OK,
)
def extract_synthetic_cbc(
    request: SyntheticCbcExtractionRequest,
) -> LabExtractionResponse:
    """Extract one known synthetic format and refuse to guess for other input."""
    try:
        report = extract_cbc_report(request.report_text)
    except ReportValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": str(error),
                "action": "Provide the documented synthetic CBC format; do not use real patient data.",
            },
        ) from error
    return _to_response(report)


@app.post("/v1/synthetic/cbc/analyses", response_model=CbcAnalysisResponse)
def analyze_synthetic_cbc(request: SyntheticCbcAnalysisRequest) -> CbcAnalysisResponse:
    """Extract synthetic CBC text and explain it in one request."""
    try:
        report = extract_cbc_report(request.report_text)
    except ReportValidationError as error:
        raise _request_error(str(error), "Provide the documented synthetic CBC format; do not use real patient data.") from error
    return _analysis(report, request.context)


@app.post(
    "/v1/synthetic/cbc/pdf-extractions",
    response_model=LabExtractionResponse,
    status_code=status.HTTP_200_OK,
)
def extract_synthetic_cbc_pdf(
    request: SyntheticCbcPdfExtractionRequest,
) -> LabExtractionResponse:
    """Extract a supported synthetic text-PDF without persisting its contents."""
    return _to_response(_pdf_report(request))


@app.post("/v1/indian-cbc/pdf-extractions", response_model=LabExtractionResponse)
def extract_indian_cbc_pdf(request: SyntheticCbcPdfExtractionRequest) -> LabExtractionResponse:
    """Extract a supported synthetic Indian CBC layout without retaining the PDF."""
    return _to_response(_indian_cbc_report(request))


@app.post("/v1/cbc/pdf-analyses", response_model=CbcAnalysisResponse)
def analyze_cbc_pdf(request: CbcPdfAnalysisRequest) -> CbcAnalysisResponse:
    """Extract and explain one uploaded PDF, so the client sends it only once."""
    report = _indian_cbc_report(request) if request.layout == "indian" else _pdf_report(request)
    return _analysis(report, request.context)
