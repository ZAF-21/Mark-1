"""Bounded, source-traceable CBC explanation for synthetic M1 reports only."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .schema import LabReport, LabResult
from .validation import CORE_TESTS, validate_report


class EvidenceSource(BaseModel):
    key: str
    title: str
    url: str


SOURCES = {
    "cbc": EvidenceSource(key="cbc", title="Complete Blood Count (CBC) — MedlinePlus", url="https://medlineplus.gov/lab-tests/complete-blood-count-cbc/"),
    "anemia": EvidenceSource(key="anemia", title="Anemia — MedlinePlus", url="https://medlineplus.gov/ency/article/000560.htm"),
    "diagnosis": EvidenceSource(key="diagnosis", title="Anemia Diagnosis — NHLBI, NIH", url="https://www.nhlbi.nih.gov/health/anemia/diagnosis"),
}


class PatientContext(BaseModel):
    """Minimum optional context. M1 accepts synthetic data only."""

    age_group: Literal["not_provided", "child", "adult", "older_adult"] = "not_provided"
    pregnancy_status: Literal["not_provided", "pregnant", "not_pregnant", "not_applicable"] = "not_provided"
    symptoms: list[Literal["fatigue", "shortness_of_breath", "dizziness", "unusual_bleeding", "fever"]] = Field(default_factory=list)


class Finding(BaseModel):
    test_name: str
    report_flag: str
    summary: str
    page_number: int | None = None
    line_number: int | None = None
    source_text: str
    sources: list[EvidenceSource]


class Explanation(BaseModel):
    statement: str
    applies_to: list[str]
    sources: list[EvidenceSource]


class MissingInformation(BaseModel):
    question: str
    why_it_matters: str
    sources: list[EvidenceSource]


class UrgencyAssessment(BaseModel):
    level: Literal["not_determined"] = "not_determined"
    statement: str
    policy_status: Literal["clinical_policy_required"] = "clinical_policy_required"


class CbcInterpretation(BaseModel):
    overall_assessment: str
    important_findings: list[Finding]
    possible_explanations: list[Explanation]
    missing_information: list[MissingInformation]
    whether_follow_up_is_needed: str
    recommended_next_steps: list[str]
    urgency_assessment: UrgencyAssessment
    limitations_and_uncertainty: list[str]
    evidence_sources: list[EvidenceSource]


def interpret_cbc(report: LabReport, context: PatientContext | None = None) -> CbcInterpretation:
    """Explain report flags without diagnosis, treatment advice, or triage thresholds.

    The report is re-checked with the shared validation rules first, so a
    ``LabReport`` from any reader is held to the same rules before it is
    explained. Only the core CBC tests are explained.
    """
    validate_report(report)
    context = context or PatientContext()
    core = [item for item in report.results if item.canonical_test_name in CORE_TESTS]
    flagged = [item for item in core if item.normalized_flag not in {None, "Normal"}]
    unflagged = [item for item in core if item.normalized_flag is None]
    not_provided = ""
    if unflagged:
        names = ", ".join(item.canonical_test_name for item in unflagged)
        not_provided = f"The report flag was not provided for {names}, so these result(s) are not treated as normal."
    if flagged:
        overall = f"The supplied report marks {len(flagged)} supported CBC result(s) as non-normal. This is not a diagnosis; the available CBC cannot identify a cause."
        if not_provided:
            overall = f"{overall} {not_provided}"
        follow_up = "Follow-up with a qualified clinician is recommended for the report-flagged result(s)."
    elif not_provided:
        overall = f"{not_provided} This is not a full assessment and does not rule out health concerns."
        follow_up = "Ask a qualified clinician to review the result(s) that have no report flag, using the laboratory's reference intervals."
    else:
        overall = "No supported result in the supplied report has a non-normal report flag. This is not a full assessment and does not rule out health concerns."
        follow_up = "Use the report in its clinical context and follow the ordering clinician's advice."
    limitations = [
        "Only report-provided flags are used; no universal reference range or severity threshold is inferred.",
        "Possible explanations are broad educational categories, not conclusions about this person.",
        "Clinical review is required before any urgency or escalation policy is used.",
    ]
    if not_provided:
        limitations.insert(0, not_provided)
    return CbcInterpretation(
        overall_assessment=overall,
        important_findings=[_finding(item) for item in flagged],
        possible_explanations=_explanations(flagged),
        missing_information=_missing(context),
        whether_follow_up_is_needed=follow_up,
        recommended_next_steps=[
            "Keep the original report and its laboratory-specific reference intervals available for a clinician.",
            "Complete the missing-context questions before treating this summary as meaningful.",
            "Do not start or change treatment based on this demo.",
        ],
        urgency_assessment=UrgencyAssessment(statement="Urgency cannot be determined safely from this early CBC engine. It has no clinician-approved critical-value or symptom-triage policy."),
        limitations_and_uncertainty=limitations,
        evidence_sources=list(SOURCES.values()),
    )


def _finding(item: LabResult) -> Finding:
    name = item.canonical_test_name.casefold()
    meanings = {
        "hemoglobin": "Hemoglobin is a protein in red blood cells that carries oxygen.",
        "wbc": "White blood cells are part of the body's immune response.",
        "platelets": "Platelets help blood clot.",
    }
    flag = item.normalized_flag or ""
    return Finding(
        test_name=item.canonical_test_name,
        report_flag=flag,
        summary=f"The report flags {item.canonical_test_name} as {flag}. {meanings.get(name, '')}".strip(),
        page_number=item.page_number,
        line_number=item.line_number,
        source_text=item.source_text,
        sources=[SOURCES["cbc"]],
    )


def _explanations(flagged: list[LabResult]) -> list[Explanation]:
    answers: list[Explanation] = []
    if any(item.canonical_test_name == "Hemoglobin" and item.normalized_flag == "Low" for item in flagged):
        answers.append(Explanation(statement="A low hemoglobin flag can occur with anemia. Broad categories clinicians consider include blood loss, reduced red-cell production, or increased red-cell destruction; this CBC alone cannot determine which, if any, applies.", applies_to=["Hemoglobin"], sources=[SOURCES["anemia"], SOURCES["diagnosis"]]))
    if len(flagged) > 1:
        answers.append(Explanation(statement="More than one supported CBC result is report-flagged. The combination may be clinically useful, but this limited engine cannot identify a cause or diagnosis from that pattern.", applies_to=[item.canonical_test_name for item in flagged], sources=[SOURCES["cbc"]]))
    return answers


def _missing(context: PatientContext) -> list[MissingInformation]:
    answers = [MissingInformation(question="What age group applies to this report?", why_it_matters="CBC reference ranges and interpretation can vary with age and other individual factors.", sources=[SOURCES["diagnosis"]]), MissingInformation(question="Is pregnancy relevant to the result?", why_it_matters="Pregnancy can affect interpretation of some blood results.", sources=[SOURCES["diagnosis"]]), MissingInformation(question="Are there symptoms or relevant medical and family history a clinician should know?", why_it_matters="Clinical history and symptoms help determine appropriate follow-up.", sources=[SOURCES["diagnosis"]])]
    if context.age_group != "not_provided": answers = answers[1:]
    if context.pregnancy_status != "not_provided": answers = [item for item in answers if "pregnancy" not in item.question.casefold()]
    if context.symptoms:
        answers = [item for item in answers if "symptoms" not in item.question.casefold()]
    return answers
