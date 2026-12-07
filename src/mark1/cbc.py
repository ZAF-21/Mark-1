"""Reader for one documented synthetic CBC text format.

This module deliberately extracts report content only. It does not interpret,
diagnose, calculate urgency, or supply clinical reference intervals. It checks
the shape of the plaintext format; whether each row is acceptable is decided by
the shared rules in ``mark1.validation``.
"""

from __future__ import annotations

import re
from decimal import Decimal

from .schema import LabReport, LabResult
from .validation import (
    CORE_TESTS,
    ReportValidationError,
    normalize_flag,
    parse_reference_interval,
    validate_report,
    validate_result,
)

__all__ = ["EXPECTED_HEADER", "ReportValidationError", "extract_cbc_report"]

EXPECTED_HEADER = "Test | Value | Unit | Reference Interval | Flag"
DOCUMENT_TYPE = "synthetic_cbc_text"
VALID_FLAGS = frozenset({"Normal", "Low", "High"})
# A plain decimal: digits with an optional fractional part. Signs (other than
# a leading minus, rejected by the shared rules as negative), exponents,
# underscores and thousands separators are not part of this synthetic format.
VALUE_PATTERN = re.compile(r"^-?[0-9]+(?:\.[0-9]+)?$")


def extract_cbc_report(text: str, *, extraction_method: str = "synthetic_pipe_text_v1") -> LabReport:
    """Read one approved synthetic CBC text layout into a validated ``LabReport``.

    The required layout is a laboratory-name line, a blank line, and a pipe-
    delimited table using ``EXPECTED_HEADER``. Rows are located by their 1-based
    ``line_number``. This intentional narrowness prevents a partial or unrelated
    report from being presented as a trustworthy extraction.
    """
    if not text.strip():
        raise ReportValidationError("The report is empty.")

    lines = text.splitlines()
    laboratory_name = lines[0].strip()
    if not laboratory_name:
        raise ReportValidationError("The laboratory name is missing from line 1.")

    header_indexes = [index for index, line in enumerate(lines) if line.strip() == EXPECTED_HEADER]
    if not header_indexes:
        raise ReportValidationError(
            "The supported CBC table header was not found. "
            "This report needs confirmation or a supported parser."
        )
    if len(header_indexes) > 1:
        raise ReportValidationError("The supported CBC table header appears more than once.")
    header_index = header_indexes[0]

    results: list[LabResult] = []
    for index in range(header_index + 1, len(lines)):
        raw_line = lines[index].strip()
        if not raw_line:
            continue
        line_number = index + 1
        columns = [column.strip() for column in raw_line.split("|")]
        if len(columns) != 5:
            raise ReportValidationError(f"Line {line_number} is not a five-column CBC result row.")

        test_name, raw_value, unit, reference_interval, report_flag = columns
        if not all((test_name, raw_value, unit, reference_interval, report_flag)):
            raise ReportValidationError(f"Line {line_number} has one or more missing result fields.")
        if test_name not in CORE_TESTS:
            raise ReportValidationError(f"Line {line_number} has unsupported CBC test {test_name!r}.")
        if report_flag not in VALID_FLAGS:
            raise ReportValidationError(f"Line {line_number} has unsupported report flag {report_flag!r}.")
        if VALUE_PATTERN.fullmatch(raw_value) is None:
            raise ReportValidationError(
                f"Line {line_number} has a non-numeric value for {test_name!r}; "
                "only plain decimal numbers are supported."
            )
        try:
            low, high = parse_reference_interval(reference_interval)
        except ReportValidationError as error:
            raise ReportValidationError(f"Line {line_number}: {test_name!r} has {error}") from error

        results.append(
            validate_result(
                LabResult(
                    canonical_test_name=test_name,
                    original_label=test_name,
                    value=Decimal(raw_value),
                    original_value_text=raw_value,
                    unit=unit,
                    reference_interval=reference_interval,
                    reference_low=low,
                    reference_high=high,
                    report_flag=report_flag,
                    normalized_flag=normalize_flag(report_flag),
                    line_number=line_number,
                    source_text=raw_line,
                    extraction_method=extraction_method,
                )
            )
        )

    return validate_report(
        LabReport(document_type=DOCUMENT_TYPE, laboratory_name=laboratory_name, results=results)
    )
