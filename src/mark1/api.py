"""Development API for the synthetic-only M1 extraction slice."""

from __future__ import annotations

import base64
import binascii
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .cbc import CbcReport, ReportValidationError, extract_cbc_report
from .interpretation import CbcInterpretation, PatientContext, interpret_cbc
from .indian_cbc.extraction import IndianCbcReport, extract_indian_cbc_pdf_bytes, to_legacy_cbc
from .pdf_extraction import PdfTextExtractionError, extract_cbc_report_from_pdf_bytes


STATIC_DIRECTORY = Path(__file__).parent / "static"
MAX_SYNTHETIC_PDF_BYTES = 20 * 1024 * 1024
MAX_SYNTHETIC_PDF_BASE64_CHARACTERS = 4 * ((MAX_SYNTHETIC_PDF_BYTES + 2) // 3)


class SyntheticCbcExtractionRequest(BaseModel):
    """A synthetic plaintext report matching the documented M1 layout."""

    report_text: str = Field(min_length=1)


class SyntheticCbcPdfExtractionRequest(BaseModel):
    """A synthetic, text-based PDF sent as base64 and never stored by the API."""

    file_name: str = Field(min_length=1)
    pdf_base64: str = Field(min_length=1)


class SyntheticCbcInterpretationRequest(SyntheticCbcExtractionRequest):
    context: PatientContext = Field(default_factory=PatientContext)


class SyntheticCbcPdfInterpretationRequest(SyntheticCbcPdfExtractionRequest):
    context: PatientContext = Field(default_factory=PatientContext)


class ExtractedCbcResult(BaseModel):
    """A source-traceable result; this model contains no clinical inference."""

    test_name: str
    value: Decimal
    unit: str
    reference_interval: str
    report_flag: str | None
    source_line: int


class SyntheticCbcExtractionResponse(BaseModel):
    """Structured extraction response for the deliberately narrow M1 scope."""

    laboratory_name: str
    results: list[ExtractedCbcResult]
    interpretation_available: bool = False
    limitation: str = (
        "Synthetic CBC extraction only. This response is not a medical "
        "interpretation, diagnosis, or urgency assessment."
    )


app = FastAPI(
    title="Mark 1",
    version="0.1.0",
    description=(
        "Development-only API for synthetic CBC extraction. Do not upload "
        "real patient documents or use this API for medical decisions."
    ),
)
app.mount("/static", StaticFiles(directory=STATIC_DIRECTORY), name="static")


def _to_response(report: CbcReport) -> SyntheticCbcExtractionResponse:
    return SyntheticCbcExtractionResponse(
        laboratory_name=report.laboratory_name,
        results=[
            ExtractedCbcResult(
                test_name=result.test_name,
                value=result.value,
                unit=result.unit,
                reference_interval=result.reference_interval,
                report_flag=result.report_flag,
                source_line=result.source_line,
            )
            for result in report.results
        ],
    )


def _pdf_report(request: SyntheticCbcPdfExtractionRequest) -> CbcReport:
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


def _indian_cbc_report(request: SyntheticCbcPdfExtractionRequest) -> IndianCbcReport:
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
    response_model=SyntheticCbcExtractionResponse,
    status_code=status.HTTP_200_OK,
)
def extract_synthetic_cbc(
    request: SyntheticCbcExtractionRequest,
) -> SyntheticCbcExtractionResponse:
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


@app.post("/v1/synthetic/cbc/interpretations", response_model=CbcInterpretation)
def interpret_synthetic_cbc(request: SyntheticCbcInterpretationRequest) -> CbcInterpretation:
    """Return a source-traceable, non-diagnostic explanation for synthetic CBC text."""
    try:
        report = extract_cbc_report(request.report_text)
    except ReportValidationError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail={"message": str(error), "action": "Provide the documented synthetic CBC format; do not use real patient data."}) from error
    return interpret_cbc(report, request.context)


@app.post(
    "/v1/synthetic/cbc/pdf-extractions",
    response_model=SyntheticCbcExtractionResponse,
    status_code=status.HTTP_200_OK,
)
def extract_synthetic_cbc_pdf(
    request: SyntheticCbcPdfExtractionRequest,
) -> SyntheticCbcExtractionResponse:
    """Extract a supported synthetic text-PDF without persisting its contents."""
    return _to_response(_pdf_report(request))


@app.post("/v1/synthetic/cbc/pdf-interpretations", response_model=CbcInterpretation)
def interpret_synthetic_cbc_pdf(request: SyntheticCbcPdfInterpretationRequest) -> CbcInterpretation:
    """Use the same extraction and interpretation services as text input."""
    return interpret_cbc(_pdf_report(request), request.context)


@app.post("/v1/indian-cbc/pdf-extractions", response_model=IndianCbcReport)
def extract_indian_cbc_pdf(request: SyntheticCbcPdfExtractionRequest) -> IndianCbcReport:
    """Extract a supported synthetic Indian CBC layout without retaining the PDF."""
    return _indian_cbc_report(request)


@app.post("/v1/indian-cbc/pdf-interpretations", response_model=CbcInterpretation)
def interpret_indian_cbc_pdf(request: SyntheticCbcPdfInterpretationRequest) -> CbcInterpretation:
    return interpret_cbc(to_legacy_cbc(_indian_cbc_report(request)), request.context)
