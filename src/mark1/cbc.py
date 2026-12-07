"""Extraction for one documented synthetic CBC text format.

This module deliberately extracts report content only. It does not interpret,
diagnose, calculate urgency, or supply clinical reference intervals.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re


EXPECTED_HEADER = "Test | Value | Unit | Reference Interval | Flag"
REQUIRED_TESTS = frozenset({"Hemoglobin", "WBC", "Platelets"})
SUPPORTED_UNITS = {"Hemoglobin": "g/dL", "WBC": "10^9/L", "Platelets": "10^9/L"}
VALID_FLAGS = frozenset({"Normal", "Low", "High"})
# A plain decimal: digits with an optional fractional part. Signs (other than
# a leading minus, rejected below as negative), exponents, underscores and
# thousands separators are not part of this synthetic format.
VALUE_PATTERN = re.compile(r"^-?[0-9]+(?:\.[0-9]+)?$")
INTERVAL_PATTERN = re.compile(r"^(?P<low>\d+(?:\.\d+)?)\s*-\s*(?P<high>\d+(?:\.\d+)?)$")


class ReportValidationError(ValueError):
    """Raised when a report does not match the one supported synthetic format."""


def check_flag_matches_reference_interval(
    location: str,
    test_name: str,
    value: Decimal,
    low: Decimal,
    high: Decimal,
    flag: str | None,
) -> None:
    """Reject a report flag that contradicts the report's own interval.

    Only the report-provided ``low``-``high`` interval (inclusive) is used; no
    clinical threshold is supplied here. ``Normal`` must lie inside it,
    ``High`` above it and ``Low`` below it. A missing or other flag (for
    example ``Borderline``) is left unchecked.
    """
    if flag is None:
        return
    expected = {"Normal": low <= value <= high, "High": value > high, "Low": value < low}.get(flag)
    if expected is False:
        raise ReportValidationError(
            f"{location}: report flag {flag!r} for {test_name!r} value {value} is inconsistent "
            f"with the report's reference interval {low}-{high}."
        )


@dataclass(frozen=True)
class CbcResult:
    """A value copied from a source row, preserving its report-specific range.

    ``source_line`` is the 1-based text line for the plaintext format and
    ``None`` for layout-based PDF rows, which are located by ``page_number``.
    """

    test_name: str
    value: Decimal
    unit: str
    reference_interval: str
    report_flag: str | None
    source_line: int | None
    page_number: int | None = None
    source_text: str | None = None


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

    header_indexes = [index for index, line in enumerate(lines) if line.strip() == EXPECTED_HEADER]
    if not header_indexes:
        raise ReportValidationError(
            "The supported CBC table header was not found. "
            "This report needs confirmation or a supported parser."
        )
    if len(header_indexes) > 1:
        raise ReportValidationError("The supported CBC table header appears more than once.")
    header_index = header_indexes[0]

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
        if test_name not in REQUIRED_TESTS:
            raise ReportValidationError(f"Line {index + 1} has unsupported CBC test {test_name!r}.")
        if test_name in seen_tests:
            raise ReportValidationError(f"Line {index + 1} repeats {test_name!r}.")
        if unit != SUPPORTED_UNITS[test_name]:
            raise ReportValidationError(
                f"Line {index + 1} has unsupported unit {unit!r} for {test_name!r}."
            )
        interval_match = INTERVAL_PATTERN.fullmatch(reference_interval)
        if interval_match is None:
            raise ReportValidationError(
                f"Line {index + 1} has malformed reference interval for {test_name!r}."
            )
        if Decimal(interval_match["low"]) > Decimal(interval_match["high"]):
            raise ReportValidationError(
                f"Line {index + 1} has descending reference interval for {test_name!r}."
            )
        if report_flag not in VALID_FLAGS:
            raise ReportValidationError(
                f"Line {index + 1} has unsupported report flag {report_flag!r}."
            )
        if VALUE_PATTERN.fullmatch(raw_value) is None:
            raise ReportValidationError(
                f"Line {index + 1} has a non-numeric value for {test_name!r}; "
                "only plain decimal numbers are supported."
            )
        value = Decimal(raw_value)
        if value < 0:
            raise ReportValidationError(f"Line {index + 1} has an invalid negative value for {test_name!r}.")
        check_flag_matches_reference_interval(
            f"Line {index + 1}",
            test_name,
            value,
            Decimal(interval_match["low"]),
            Decimal(interval_match["high"]),
            report_flag,
        )
        seen_tests.add(test_name)
        results.append(
            CbcResult(
                test_name=test_name,
                value=value,
                unit=unit,
                reference_interval=reference_interval,
                report_flag=report_flag,
                source_line=index + 1,
                source_text=raw_line,
            )
        )

    if not results:
        raise ReportValidationError("The report contains no CBC result rows.")

    missing_tests = REQUIRED_TESTS - seen_tests
    if missing_tests:
        names = ", ".join(sorted(missing_tests))
        raise ReportValidationError(f"The report is missing required CBC tests: {names}.")

    return CbcReport(laboratory_name=laboratory_name, results=tuple(results))
