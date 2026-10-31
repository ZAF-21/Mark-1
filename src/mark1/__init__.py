"""Mark 1's deliberately narrow, synthetic-data-only first vertical slice."""

from .cbc import CbcReport, CbcResult, ReportValidationError, extract_cbc_report

__all__ = [
    "CbcReport",
    "CbcResult",
    "ReportValidationError",
    "extract_cbc_report",
]
