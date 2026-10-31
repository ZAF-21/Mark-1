"""Extraction for one documented synthetic CBC text format.

This module deliberately extracts report content only. It does not interpret,
diagnose, calculate urgency, or supply clinical reference intervals.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


EXPECTED_HEADER = "Test | Value | Unit | Reference Interval | Flag"
REQUIRED_TESTS = frozenset({"Hemoglobin", "WBC", "Platelets"})


class ReportValidationError(ValueError):
    """Raised when a report does not match the one supported synthetic format."""


@dataclass(frozen=True)
class CbcResult:
    """A value copied from a source row, preserving its report-specific range."""

    test_name: str
    value: Decimal
    unit: str
    reference_interval: str
    report_flag: str
    source_line: int


@dataclass(frozen=True)
class CbcReport:
    """Structured contents of a validated synthetic CBC report."""

    laboratory_name: str
    results: tuple[CbcResult, ...]


def extract_cbc_report(text: str) -> CbcReport:
    """Extract one approved synthetic CBC text layout.

    The required layout is a laboratory-name line, a blank line, and a pipe-
    delimited table using ``EXPECTED_HEADER``. The parser rejects missing
    mandatory tests, duplicate tests, missing values or units, and malformed
    table rows. This intentional narrowness prevents a partial or unrelated
    report from being presented as a trustworthy extraction.
    """
    if not text.strip():
        raise ReportValidationError("The report is empty.")

    lines = text.splitlines()
    laboratory_name = lines[0].strip()
    if not laboratory_name:
        raise ReportValidationError("The laboratory name is missing from line 1.")

    try:
        header_index = next(
            index for index, line in enumerate(lines) if line.strip() == EXPECTED_HEADER
        )
    except StopIteration as error:
        raise ReportValidationError(
            "The supported CBC table header was not found. "
            "This report needs confirmation or a supported parser."
        ) from error

    results: list[CbcResult] = []
    seen_tests: set[str] = set()
    for index in range(header_index + 1, len(lines)):
        raw_line = lines[index].strip()
        if not raw_line:
            continue
        columns = [column.strip() for column in raw_line.split("|")]
        if len(columns) != 5:
            raise ReportValidationError(
                f"Line {index + 1} is not a five-column CBC result row."
            )

        test_name, raw_value, unit, reference_interval, report_flag = columns
        if not all((test_name, raw_value, unit, reference_interval, report_flag)):
            raise ReportValidationError(
                f"Line {index + 1} has one or more missing result fields."
            )
        if test_name in seen_tests:
            raise ReportValidationError(f"Line {index + 1} repeats {test_name!r}.")
        try:
            value = Decimal(raw_value)
        except InvalidOperation as error:
            raise ReportValidationError(
                f"Line {index + 1} has a non-numeric value for {test_name!r}."
            ) from error

        seen_tests.add(test_name)
        results.append(
            CbcResult(
                test_name=test_name,
                value=value,
                unit=unit,
                reference_interval=reference_interval,
                report_flag=report_flag,
                source_line=index + 1,
            )
        )

    if not results:
        raise ReportValidationError("The report contains no CBC result rows.")

    missing_tests = REQUIRED_TESTS - seen_tests
    if missing_tests:
        names = ", ".join(sorted(missing_tests))
        raise ReportValidationError(f"The report is missing required CBC tests: {names}.")

    return CbcReport(laboratory_name=laboratory_name, results=tuple(results))
