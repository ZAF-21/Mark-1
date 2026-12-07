from pathlib import Path

from mark1 import extract_cbc_report
from mark1.interpretation import PatientContext, interpret_cbc


FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_cbc.txt"


def test_normal_report_stays_non_diagnostic() -> None:
    result = interpret_cbc(extract_cbc_report(FIXTURE.read_text(encoding="utf-8")))
    assert result.important_findings == []
    assert result.urgency_assessment.level == "not_determined"
    assert "does not rule out" in result.overall_assessment


def test_low_hemoglobin_has_bounded_evidence_backed_explanation() -> None:
    report = extract_cbc_report(FIXTURE.read_text(encoding="utf-8").replace("Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal", "Hemoglobin | 10.0 | g/dL | 12.0-15.5 | Low"))
    result = interpret_cbc(report)
    assert result.important_findings[0].test_name == "Hemoglobin"
    assert "cannot determine" in result.possible_explanations[0].statement
    assert result.possible_explanations[0].sources[0].url.startswith("https://")


def test_context_removes_questions_that_are_already_answered() -> None:
    report = extract_cbc_report(FIXTURE.read_text(encoding="utf-8"))
    result = interpret_cbc(report, PatientContext(age_group="adult", pregnancy_status="not_pregnant"))
    assert all("age group" not in item.question for item in result.missing_information)
    assert all("pregnancy" not in item.question.casefold() for item in result.missing_information)


def test_symptom_context_does_not_repeat_the_history_question() -> None:
    report = extract_cbc_report(FIXTURE.read_text(encoding="utf-8"))
    result = interpret_cbc(report, PatientContext(symptoms=["fatigue"]))
    assert all("symptoms" not in item.question.casefold() for item in result.missing_information)


def test_interpreter_rechecks_a_report_from_any_reader() -> None:
    import pytest

    from mark1 import ReportValidationError

    report = extract_cbc_report(FIXTURE.read_text(encoding="utf-8"))
    tampered = report.model_copy(update={"results": [report.results[0].model_copy(update={"normalized_flag": "Low"}), *report.results[1:]]})
    with pytest.raises(ReportValidationError, match="does not match the printed flag"):
        interpret_cbc(tampered)


def test_findings_cite_the_text_line() -> None:
    report = extract_cbc_report(FIXTURE.read_text(encoding="utf-8").replace("Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal", "Hemoglobin | 10.0 | g/dL | 12.0-15.5 | Low"))
    finding = interpret_cbc(report).important_findings[0]
    assert (finding.line_number, finding.page_number) == (4, None)
    assert finding.source_text == "Hemoglobin | 10.0 | g/dL | 12.0-15.5 | Low"
