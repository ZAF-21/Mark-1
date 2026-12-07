from __future__ import annotations

import base64
from pathlib import Path

import fitz
import pytest
from fastapi import HTTPException

from mark1.api import (
    CbcPdfAnalysisRequest,
    SyntheticCbcAnalysisRequest,
    SyntheticCbcExtractionRequest,
    SyntheticCbcPdfExtractionRequest,
    analyze_cbc_pdf,
    analyze_synthetic_cbc,
    app,
    extract_synthetic_cbc,
    extract_synthetic_cbc_pdf,
    health_check,
)
from mark1.interpretation import PatientContext


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_cbc.txt"


def test_health_check_is_non_clinical_liveness_signal() -> None:
    assert health_check() == {"status": "ok"}


def test_extraction_endpoint_returns_source_traceable_data() -> None:
    response = extract_synthetic_cbc(
        SyntheticCbcExtractionRequest(
            report_text=FIXTURE_PATH.read_text(encoding="utf-8")
        )
    )

    assert response.interpretation_available is False
    assert "not a medical interpretation" in response.limitation
    assert response.document_type == "synthetic_cbc_text"
    assert response.results[0].canonical_test_name == "Hemoglobin"
    assert response.results[0].line_number == 4
    assert response.results[0].page_number is None


def test_extraction_endpoint_returns_422_for_unsupported_report() -> None:
    with pytest.raises(HTTPException) as error:
        extract_synthetic_cbc(SyntheticCbcExtractionRequest(report_text="not a CBC"))

    assert error.value.status_code == 422
    assert error.value.detail["action"].startswith("Provide the documented")


def test_pdf_extraction_endpoint_returns_source_traceable_data() -> None:
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(FIXTURE_PATH.read_text(encoding="utf-8").splitlines()):
        page.insert_text((72, 72 + index * 18), line, fontsize=11)
    pdf_bytes = document.tobytes()
    document.close()

    response = extract_synthetic_cbc_pdf(
        SyntheticCbcPdfExtractionRequest(
            file_name="synthetic-cbc.pdf",
            pdf_base64=base64.b64encode(pdf_bytes).decode("ascii"),
        )
    )

    assert response.laboratory_name == "Example Diagnostic Laboratory"
    assert response.interpretation_available is False


def test_pdf_extraction_endpoint_rejects_non_pdf_names() -> None:
    with pytest.raises(HTTPException) as error:
        extract_synthetic_cbc_pdf(
            SyntheticCbcPdfExtractionRequest(file_name="not-a-pdf.txt", pdf_base64="YWJj")
        )

    assert error.value.status_code == 422


def test_app_exposes_demo_interface_and_pdf_endpoint() -> None:
    paths = {route.path for route in app.routes}

    assert "/" in paths
    assert "/static" in paths
    assert "/v1/synthetic/cbc/pdf-extractions" in paths
    assert "/v1/synthetic/cbc/analyses" in paths
    assert "/v1/cbc/pdf-analyses" in paths
    assert not any(path.endswith("interpretations") for path in paths)


def _fixture_pdf_base64(text: str) -> str:
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(text.splitlines()):
        page.insert_text((72, 72 + index * 18), line, fontsize=11)
    encoded = base64.b64encode(document.tobytes()).decode("ascii")
    document.close()
    return encoded


LOW_HB_TEXT = FIXTURE_PATH.read_text(encoding="utf-8").replace(
    "Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal", "Hemoglobin | 10.0 | g/dL | 12.0-15.5 | Low"
)


def test_text_analysis_returns_report_and_interpretation_together() -> None:
    response = analyze_synthetic_cbc(SyntheticCbcAnalysisRequest(report_text=LOW_HB_TEXT))
    assert response.report.results[0].canonical_test_name == "Hemoglobin"
    assert response.report.interpretation_available is False
    assert response.interpretation.important_findings[0].test_name == "Hemoglobin"
    assert response.interpretation.urgency_assessment.level == "not_determined"


def test_pdf_analysis_returns_both_results_from_one_upload() -> None:
    response = analyze_cbc_pdf(
        CbcPdfAnalysisRequest(file_name="synthetic-cbc.pdf", pdf_base64=_fixture_pdf_base64(LOW_HB_TEXT))
    )
    assert response.report.laboratory_name == "Example Diagnostic Laboratory"
    assert response.report.results[0].canonical_test_name == "Hemoglobin"
    assert response.interpretation.important_findings[0].test_name == "Hemoglobin"


def test_pdf_analysis_uses_the_context_the_user_chose() -> None:
    encoded = _fixture_pdf_base64(LOW_HB_TEXT)
    without = analyze_cbc_pdf(CbcPdfAnalysisRequest(file_name="x.pdf", pdf_base64=encoded))
    with_age = analyze_cbc_pdf(
        CbcPdfAnalysisRequest(file_name="x.pdf", pdf_base64=encoded, context=PatientContext(age_group="adult"))
    )
    asked = lambda response: [item.question for item in response.interpretation.missing_information]  # noqa: E731
    assert any("age group" in question for question in asked(without))
    assert not any("age group" in question for question in asked(with_age))


def test_pdf_analysis_routes_the_indian_layout_to_the_indian_reader() -> None:
    with pytest.raises(HTTPException) as error:
        analyze_cbc_pdf(
            CbcPdfAnalysisRequest(file_name="x.pdf", pdf_base64=_fixture_pdf_base64("Not a CBC table"), layout="indian")
        )
    assert "Indian CBC" in error.value.detail["action"]


def test_demo_ui_uploads_each_pdf_once() -> None:
    app_js = (Path(__file__).parents[1] / "src" / "mark1" / "static" / "app.js").read_text(encoding="utf-8")
    assert app_js.count("readPdfAsBase64(") == 2  # the definition and a single call
    assert "interpretations" not in app_js
    assert "/v1/cbc/pdf-analyses" in app_js


def test_demo_ui_reads_the_shared_lab_report_fields() -> None:
    app_js = (Path(__file__).parents[1] / "src" / "mark1" / "static" / "app.js").read_text(encoding="utf-8")
    for removed in ("original_unit", "original_reference_interval", "original_report_flag", "source_line", "renderIndianResult"):
        assert removed not in app_js
    for field in ("canonical_test_name", "original_value_text", "reference_interval", "report_flag", "page_number", "line_number", "source_text"):
        assert f"result.{field}" in app_js
