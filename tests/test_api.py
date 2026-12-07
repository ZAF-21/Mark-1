from __future__ import annotations

import base64
from pathlib import Path

import fitz
import pytest
from fastapi import HTTPException

from mark1.api import (
    SyntheticCbcExtractionRequest,
    SyntheticCbcPdfExtractionRequest,
    app,
    extract_synthetic_cbc,
    extract_synthetic_cbc_pdf,
    health_check,
    interpret_synthetic_cbc,
    SyntheticCbcInterpretationRequest,
)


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
    assert "/v1/synthetic/cbc/interpretations" in paths


def test_interpretation_endpoint_returns_requested_sections() -> None:
    text = FIXTURE_PATH.read_text(encoding="utf-8").replace("Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal", "Hemoglobin | 10.0 | g/dL | 12.0-15.5 | Low")
    response = interpret_synthetic_cbc(SyntheticCbcInterpretationRequest(report_text=text))
    assert response.important_findings[0].test_name == "Hemoglobin"
    assert response.urgency_assessment.level == "not_determined"


def test_demo_ui_reads_the_shared_lab_report_fields() -> None:
    app_js = (Path(__file__).parents[1] / "src" / "mark1" / "static" / "app.js").read_text(encoding="utf-8")
    for removed in ("original_unit", "original_reference_interval", "original_report_flag", "source_line", "renderIndianResult"):
        assert removed not in app_js
    for field in ("canonical_test_name", "original_value_text", "reference_interval", "report_flag", "page_number", "line_number", "source_text"):
        assert f"result.{field}" in app_js
