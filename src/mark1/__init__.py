"""Mark 1's deliberately narrow, synthetic-data-only first vertical slice."""

from .cbc import extract_cbc_report
from .pdf_extraction import (
    PdfTextExtractionError,
    extract_cbc_report_from_pdf,
    extract_cbc_report_from_pdf_bytes,
)
from .schema import LabReport, LabResult
from .validation import ReportValidationError, validate_report

__all__ = [
    "LabReport",
    "LabResult",
    "ReportValidationError",
    "validate_report",
    "extract_cbc_report",
    "PdfTextExtractionError",
    "extract_cbc_report_from_pdf",
    "extract_cbc_report_from_pdf_bytes",
]
