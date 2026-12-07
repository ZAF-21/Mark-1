"""One result model shared by every Mark 1 report reader and the interpreter.

Each reader (plain text, text PDF, Indian layout PDF, or any future reader)
produces a ``LabReport``; ``mark1.validation`` checks it with the same rules
regardless of where it came from. The models deliberately hold no patient
identity fields, and refuse unknown fields so none can be added in passing.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

NormalizedFlag = Literal["Low", "High", "Normal", "Borderline"]


class LabResult(BaseModel):
    """One report row: what was printed, what it parses to, and where it was found."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    canonical_test_name: str
    original_label: str
    value: Decimal
    original_value_text: str
    unit: str
    reference_interval: str
    reference_low: Decimal
    reference_high: Decimal
    report_flag: str | None = None
    normalized_flag: NormalizedFlag | None = None
    page_number: int | None = None
    line_number: int | None = None
    source_text: str
    source_bbox: tuple[float, float, float, float] | None = None
    extraction_method: str


class LabReport(BaseModel):
    """A validated report: report-level metadata and its results, nothing about the patient."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: str = "lab-report-v1"
    document_type: str
    laboratory_name: str | None = None
    results: list[LabResult]
