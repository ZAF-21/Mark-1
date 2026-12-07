"""Validation rules shared by every reader that produces a ``LabReport``.

Readers decide how to find a row in their format. Whether that row is
acceptable is decided here, so a plaintext reader, a layout PDF reader and any
future reader (an LLM-based one included) are held to the same checks:

* each test has an explicit allow-list of units, and units are never converted;
* reference intervals are parsed from the printed text only, never supplied;
* a value, its printed text, the printed interval and its parsed bounds, and the
  printed flag and its normalized form must all agree with each other;
* a ``Normal``/``High``/``Low`` flag must agree with the report's own interval;
* a report must hold each core test exactly once.

No clinical threshold of any kind is used.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from .schema import LabReport, LabResult, NormalizedFlag


class ReportValidationError(ValueError):
    """Raised when a report or one of its results fails a shared validation rule."""


CORE_TESTS: tuple[str, ...] = ("Hemoglobin", "WBC", "Platelets")

# Explicit per-test allow-list of report units, compared case-insensitively.
# A unit that is valid for one test is not accepted for another.
_PERCENT = frozenset({"%"})
_COUNT_PER_CUMM = frozenset({"10^3/cumm", "cells/cumm", "/cumm", "cumm"})
SUPPORTED_UNITS: dict[str, frozenset[str]] = {
    "Hemoglobin": frozenset({"g/dl", "g/l", "gm%"}),
    "WBC": frozenset({"10^9/l"}) | _COUNT_PER_CUMM,
    "Platelets": frozenset({"10^9/l", "lakhs/cumm"}) | _COUNT_PER_CUMM,
    "Total RBC count": frozenset({"10^12/l", "10^6/cumm", "mill/cumm", "million/cumm"}),
    "Packed Cell Volume": _PERCENT,
    "Mean Corpuscular Volume": frozenset({"fl"}),
    "Mean Corpuscular Hemoglobin": frozenset({"pg"}),
    "Mean Corpuscular Hemoglobin Concentration": frozenset({"g/dl", "g/l"}),
    "Red Cell Distribution Width": _PERCENT,
    "Neutrophils": _PERCENT,
    "Lymphocytes": _PERCENT,
    "Eosinophils": _PERCENT,
    "Monocytes": _PERCENT,
    "Basophils": _PERCENT,
}

FLAG_MAP: dict[str, NormalizedFlag] = {
    "l": "Low", "low": "Low", "h": "High", "high": "High",
    "normal": "Normal", "borderline": "Borderline",
}

# A decimal number, optionally with comma thousands separators (1,013.4).
NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
_VALUE_TEXT = re.compile(rf"^-?{NUMBER}$")
INTERVAL = re.compile(rf"^({NUMBER})\s*(?:-|–|to)\s*({NUMBER})\s*(%?)$", re.I)


def is_allowed_unit(unit: str, canonical_test_name: str) -> bool:
    """Return whether ``unit`` is on the allow-list for this test."""
    return unit.casefold() in SUPPORTED_UNITS.get(canonical_test_name, frozenset())


def normalize_flag(flag: str) -> NormalizedFlag | None:
    """Map a printed flag such as ``H`` to ``High``; ``None`` if it is not recognized."""
    return FLAG_MAP.get(flag.strip().casefold())


def parse_reference_interval(text: str) -> tuple[Decimal, Decimal]:
    """Parse a complete, ascending, two-bound interval exactly as printed."""
    match = INTERVAL.fullmatch(text.strip())
    if match is None:
        raise ReportValidationError(f"malformed reference interval {text!r}.")
    low = Decimal(match.group(1).replace(",", ""))
    high = Decimal(match.group(2).replace(",", ""))
    if low > high:
        raise ReportValidationError(f"descending reference interval {text!r}.")
    return low, high


def check_flag_matches_reference_interval(
    location: str,
    test_name: str,
    value: Decimal,
    low: Decimal,
    high: Decimal,
    flag: str | None,
) -> None:
    """Reject a normalized flag that contradicts the report's own interval.

    The interval is inclusive. ``Normal`` must lie inside it, ``High`` above it
    and ``Low`` below it. A missing or ``Borderline`` flag is not checked.
    """
    expected = {"Normal": low <= value <= high, "High": value > high, "Low": value < low}.get(flag or "")
    if expected is False:
        raise ReportValidationError(
            f"{location}: report flag {flag!r} for {test_name!r} value {value} is inconsistent "
            f"with the report's reference interval {low}-{high}."
        )


def validate_result(result: LabResult) -> LabResult:
    """Apply every per-row rule to one result and return it unchanged."""
    where = _location(result)
    name = result.canonical_test_name

    if not is_allowed_unit(result.unit, name):
        raise ReportValidationError(f"{where}: unsupported unit {result.unit!r} for {name!r}.")

    if not result.value.is_finite():
        raise ReportValidationError(f"{where}: non-finite value for {name!r}.")
    if result.value < 0:
        raise ReportValidationError(f"{where}: invalid negative value for {name!r}.")
    if not _VALUE_TEXT.fullmatch(result.original_value_text) or _decimal(result.original_value_text) != result.value:
        raise ReportValidationError(
            f"{where}: the value for {name!r} does not match its printed text {result.original_value_text!r}."
        )

    try:
        low, high = parse_reference_interval(result.reference_interval)
    except ReportValidationError as error:
        raise ReportValidationError(f"{where}: {name!r} has {error}") from error
    if (low, high) != (result.reference_low, result.reference_high):
        raise ReportValidationError(
            f"{where}: the reference bounds for {name!r} do not match the printed reference interval "
            f"{result.reference_interval!r}."
        )

    expected_flag = normalize_flag(result.report_flag) if result.report_flag is not None else None
    if result.report_flag is not None and expected_flag is None:
        raise ReportValidationError(f"{where}: unsupported report flag {result.report_flag!r} for {name!r}.")
    if result.normalized_flag != expected_flag:
        raise ReportValidationError(
            f"{where}: the normalized flag {result.normalized_flag!r} for {name!r} does not match the "
            f"printed flag {result.report_flag!r}."
        )
    check_flag_matches_reference_interval(where, name, result.value, low, high, result.normalized_flag)
    return result


def validate_report(report: LabReport) -> LabReport:
    """Apply every per-row and per-report rule and return the report unchanged."""
    if not report.results:
        raise ReportValidationError("The report contains no CBC result rows.")
    for result in report.results:
        validate_result(result)

    names = [result.canonical_test_name for result in report.results]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ReportValidationError(
            f"Duplicate canonical CBC parameters were found: {', '.join(duplicates)}. "
            "Manual confirmation is required."
        )
    missing = [name for name in CORE_TESTS if name not in names]
    if missing:
        raise ReportValidationError(
            f"The supported CBC core fields are incomplete; missing: {', '.join(missing)}. "
            "Manual confirmation is required."
        )
    return report


def _location(result: LabResult) -> str:
    if result.page_number is not None:
        return f"Page {result.page_number}"
    if result.line_number is not None:
        return f"Line {result.line_number}"
    return "Result"


def _decimal(text: str) -> Decimal | None:
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None
