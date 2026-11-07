from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

from mark1.api import SyntheticCbcExtractionRequest, extract_synthetic_cbc, health_check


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
    assert response.results[0].test_name == "Hemoglobin"
    assert response.results[0].source_line == 4


def test_extraction_endpoint_returns_422_for_unsupported_report() -> None:
    with pytest.raises(HTTPException) as error:
        extract_synthetic_cbc(SyntheticCbcExtractionRequest(report_text="not a CBC"))

    assert error.value.status_code == 422
    assert error.value.detail["action"].startswith("Provide the documented")
