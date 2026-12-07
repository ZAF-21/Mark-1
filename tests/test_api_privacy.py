"""Request-size limits and no-logging guarantees for the API."""

from __future__ import annotations

import base64
import logging

import fitz
import pytest
from fastapi.testclient import TestClient

from mark1.api import MAX_REQUEST_BODY_BYTES, MAX_SYNTHETIC_PDF_BASE64_CHARACTERS, app

SENTINEL_LAB = "Sentinel Synthetic Laboratory"
TEXT = (
    f"{SENTINEL_LAB}\n\n"
    "Test | Value | Unit | Reference Interval | Flag\n"
    "Hemoglobin | 10.0 | g/dL | 12.0-15.5 | Low\n"
    "WBC | 6.8 | 10^9/L | 4.0-11.0 | Normal\n"
    "Platelets | 245 | 10^9/L | 150-450 | Normal\n"
)

client = TestClient(app)


def _pdf_base64(text: str) -> str:
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(text.splitlines()):
        page.insert_text((72, 72 + index * 18), line, fontsize=11)
    data = document.tobytes()
    document.close()
    return base64.b64encode(data).decode("ascii")


def test_oversized_base64_is_rejected_with_413_and_not_echoed() -> None:
    payload = "QUJD" * (MAX_SYNTHETIC_PDF_BASE64_CHARACTERS // 4 + 1)
    response = client.post(
        "/v1/synthetic/cbc/pdf-extractions",
        content=f'{{"file_name": "x.pdf", "pdf_base64": "{payload}"}}',
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413
    assert "QUJD" not in response.text


def test_declared_oversized_body_is_refused_before_it_is_read() -> None:
    def never_read():
        raise AssertionError("the body must not be read")
        yield b""  # pragma: no cover

    response = client.post(
        "/v1/synthetic/cbc/pdf-extractions",
        content=never_read(),
        headers={"content-type": "application/json", "content-length": str(MAX_REQUEST_BODY_BYTES + 1)},
    )
    assert response.status_code == 413


def test_validation_errors_do_not_echo_submitted_values() -> None:
    response = client.post(
        "/v1/synthetic/cbc/extractions",
        json={"report_text": 12345678, "unexpected": SENTINEL_LAB},
    )
    assert response.status_code == 422
    assert "12345678" not in response.text
    assert SENTINEL_LAB not in response.text


def test_no_request_body_or_extracted_text_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    encoded = _pdf_base64(TEXT)
    with caplog.at_level(logging.DEBUG):
        client.post("/v1/synthetic/cbc/extractions", json={"report_text": TEXT})
        client.post("/v1/synthetic/cbc/pdf-extractions", json={"file_name": "x.pdf", "pdf_base64": encoded})
        client.post("/v1/indian-cbc/pdf-extractions", json={"file_name": "x.pdf", "pdf_base64": encoded})
        client.post("/v1/synthetic/cbc/extractions", json={"report_text": "not a CBC " + SENTINEL_LAB})
    logged = caplog.text + " ".join(str(record.args) for record in caplog.records)
    assert SENTINEL_LAB not in logged
    assert "Hemoglobin" not in logged
    assert encoded[:40] not in logged
