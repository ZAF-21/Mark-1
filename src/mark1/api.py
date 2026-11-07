"""Development API for the synthetic-only M1 extraction slice."""

from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from .cbc import CbcReport, ReportValidationError, extract_cbc_report


class SyntheticCbcExtractionRequest(BaseModel):
    """A synthetic plaintext report matching the documented M1 layout."""

    report_text: str = Field(min_length=1)


class ExtractedCbcResult(BaseModel):
    """A source-traceable result; this model contains no clinical inference."""

    test_name: str
    value: Decimal
    unit: str
    reference_interval: str
    report_flag: str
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


@app.get("/health")
def health_check() -> dict[str, str]:
    """Return a non-clinical liveness signal for local development."""
    return {"status": "ok"}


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
