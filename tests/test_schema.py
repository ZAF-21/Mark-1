from decimal import Decimal

import pytest
from pydantic import ValidationError

from mark1.schema import LabReport, LabResult


def _result(**overrides: object) -> LabResult:
    fields: dict[str, object] = {
        "canonical_test_name": "Hemoglobin",
        "original_label": "Hb",
        "value": Decimal("13.4"),
        "original_value_text": "13.4",
        "unit": "g/dL",
        "reference_interval": "12.0-15.5",
        "reference_low": Decimal("12.0"),
        "reference_high": Decimal("15.5"),
        "report_flag": None,
        "normalized_flag": None,
        "page_number": 1,
        "source_text": "Hb 13.4 g/dL 12.0-15.5",
        "extraction_method": "test",
    }
    fields.update(overrides)
    return LabResult(**fields)


def test_lab_result_keeps_printed_text_beside_parsed_values() -> None:
    result = _result(report_flag="H", normalized_flag="High", value=Decimal("16.1"), original_value_text="16.1")
    assert result.report_flag == "H" and result.normalized_flag == "High"
    assert result.reference_low == Decimal("12.0") and result.reference_high == Decimal("15.5")
    assert result.source_bbox is None


def test_lab_result_rejects_an_unknown_normalized_flag() -> None:
    with pytest.raises(ValidationError):
        _result(normalized_flag="Critical")


@pytest.mark.parametrize("field", ["patient_name", "age", "sex", "patient_id", "phone", "address"])
def test_models_have_no_patient_identity_fields_and_refuse_extra_ones(field: str) -> None:
    assert field not in LabResult.model_fields
    assert field not in LabReport.model_fields
    with pytest.raises(ValidationError):
        _result(**{field: "synthetic"})
    with pytest.raises(ValidationError):
        LabReport(document_type="cbc", results=[], **{field: "synthetic"})


def test_lab_report_defaults() -> None:
    report = LabReport(document_type="synthetic_cbc_text", results=[_result()])
    assert report.schema_version == "lab-report-v1"
    assert report.laboratory_name is None
