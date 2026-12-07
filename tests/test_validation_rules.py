"""The shared rules every reader's LabReport must pass, tested without any parser."""

from decimal import Decimal

import pytest

from mark1.schema import LabReport, LabResult
from mark1.validation import (
    ReportValidationError,
    is_allowed_unit,
    normalize_flag,
    parse_reference_interval,
    validate_report,
    validate_result,
)


def _result(name: str = "Hemoglobin", value: str = "13.4", unit: str = "g/dL", interval: str = "12.0-15.5", flag: str | None = "Normal", **overrides: object) -> LabResult:
    low, high = parse_reference_interval(interval)
    fields: dict[str, object] = {
        "canonical_test_name": name, "original_label": name, "value": Decimal(value.replace(",", "")),
        "original_value_text": value, "unit": unit, "reference_interval": interval,
        "reference_low": low, "reference_high": high, "report_flag": flag,
        "normalized_flag": normalize_flag(flag) if flag else None, "page_number": 1,
        "source_text": f"{name} {value} {unit} {interval}", "extraction_method": "test",
    }
    fields.update(overrides)
    return LabResult(**fields)


def _report(*results: LabResult) -> LabReport:
    return LabReport(document_type="test", results=list(results))


CORE = (_result(), _result("WBC", "6.8", "10^9/L", "4.0-11.0"), _result("Platelets", "245", "10^9/L", "150-450"))


def test_accepts_a_consistent_core_report() -> None:
    report = _report(*CORE)
    assert validate_report(report) is report


@pytest.mark.parametrize(("name", "unit", "allowed"), [
    ("Hemoglobin", "g/dL", True), ("Hemoglobin", "GM%", True), ("Hemoglobin", "fl", False),
    ("Mean Corpuscular Volume", "fL", True), ("Platelets", "lakhs/cumm", True), ("WBC", "lakhs/cumm", False),
    ("Unknown test", "%", False),
])
def test_units_are_allowed_per_test(name: str, unit: str, allowed: bool) -> None:
    assert is_allowed_unit(unit, name) is allowed


@pytest.mark.parametrize(("text", "bounds"), [
    ("12.0-15.5", (Decimal("12.0"), Decimal("15.5"))), ("4,000 - 11,000", (Decimal("4000"), Decimal("11000"))),
    ("150 to 450", (Decimal("150"), Decimal("450"))), ("40–80 %", (Decimal("40"), Decimal("80"))),
])
def test_parses_printed_reference_intervals(text: str, bounds: tuple[Decimal, Decimal]) -> None:
    assert parse_reference_interval(text) == bounds


@pytest.mark.parametrize(("text", "message"), [("12.0-", "malformed reference interval"), ("15.5-12.0", "descending reference interval"), ("<5", "malformed reference interval")])
def test_rejects_unusable_reference_intervals(text: str, message: str) -> None:
    with pytest.raises(ReportValidationError, match=message):
        parse_reference_interval(text)


@pytest.mark.parametrize(("result", "message"), [
    (_result(unit="fl"), "unsupported unit"),
    (_result(value="16.0"), "inconsistent with the report's reference interval"),
    (_result(flag="H"), "inconsistent with the report's reference interval"),
    (_result(reference_high=Decimal("17")), "do not match the printed reference interval"),
    (_result(original_value_text="14.4"), "does not match its printed text"),
    (_result(original_value_text="1.34E+1"), "does not match its printed text"),
    (_result(normalized_flag="Low"), "does not match the printed flag"),
    (_result(flag=None, normalized_flag="Normal"), "does not match the printed flag"),
    (_result(value="-1", flag=None), "negative"),
])
def test_rejects_an_internally_inconsistent_result(result: LabResult, message: str) -> None:
    with pytest.raises(ReportValidationError, match=f"Page 1: .*{message}"):
        validate_result(result)


def test_location_uses_line_number_when_there_is_no_page() -> None:
    with pytest.raises(ReportValidationError, match="Line 7: "):
        validate_result(_result(unit="fl", page_number=None, line_number=7))


def test_report_rules_require_core_tests_without_duplicates() -> None:
    with pytest.raises(ReportValidationError, match="core fields are incomplete.*Platelets"):
        validate_report(_report(*CORE[:2]))
    with pytest.raises(ReportValidationError, match="Duplicate canonical CBC parameters.*Hemoglobin"):
        validate_report(_report(*CORE, _result()))
    with pytest.raises(ReportValidationError, match="no CBC result rows"):
        validate_report(_report())


def test_report_rules_check_every_result() -> None:
    with pytest.raises(ReportValidationError, match="unsupported unit"):
        validate_report(_report(*CORE, _result("Mean Corpuscular Volume", "88", "pg", "80-100")))
