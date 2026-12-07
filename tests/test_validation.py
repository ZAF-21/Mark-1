import base64
from decimal import Decimal
from pathlib import Path

import fitz
import pytest
from fastapi import HTTPException

from mark1 import ReportValidationError, extract_cbc_report
from mark1.api import (
    MAX_SYNTHETIC_PDF_BASE64_CHARACTERS,
    SyntheticCbcPdfExtractionRequest,
    SyntheticCbcPdfInterpretationRequest,
    extract_synthetic_cbc_pdf,
    interpret_synthetic_cbc,
    interpret_synthetic_cbc_pdf,
)


TEXT = (Path(__file__).parent / "fixtures" / "synthetic_cbc.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("replacement", "message"),
    [
        ("Hemoglobin | NaN | g/dL | 12.0-15.5 | Normal", "non-numeric"),
        ("Hemoglobin | Infinity | g/dL | 12.0-15.5 | Normal", "non-numeric"),
        ("Hemoglobin | -1 | g/dL | 12.0-15.5 | Normal", "negative"),
        ("Hemoglobin | 13.4 | mg/dL | 12.0-15.5 | Normal", "unsupported unit"),
        ("Hemoglobin | 13.4 | g/dL | malformed | Normal", "malformed reference"),
        ("Hemoglobin | 13.4 | g/dL | 15.5-12.0 | Normal", "descending reference"),
        ("Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Unknown", "unsupported report flag"),
    ],
)
def test_rejects_invalid_supported_rows(replacement: str, message: str) -> None:
    report = TEXT.replace("Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal", replacement)
    with pytest.raises(ReportValidationError, match=message): extract_cbc_report(report)


@pytest.mark.parametrize(
    "replacement",
    [
        "Hemoglobin | 16.0 | g/dL | 12.0-15.5 | Normal",
        "Hemoglobin | 11.9 | g/dL | 12.0-15.5 | Normal",
        "Hemoglobin | 13.4 | g/dL | 12.0-15.5 | High",
        "Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Low",
        "Hemoglobin | 15.5 | g/dL | 12.0-15.5 | High",
        "Hemoglobin | 10.0 | g/dL | 12.0-15.5 | High",
        "Hemoglobin | 16.0 | g/dL | 12.0-15.5 | Low",
    ],
)
def test_rejects_a_flag_that_contradicts_the_reports_own_range(replacement: str) -> None:
    report = TEXT.replace("Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal", replacement)
    with pytest.raises(ReportValidationError, match="Line 4: .*inconsistent with the report's reference interval"):
        extract_cbc_report(report)


@pytest.mark.parametrize(
    "replacement",
    [
        "Hemoglobin | 12.0 | g/dL | 12.0-15.5 | Normal",
        "Hemoglobin | 15.5 | g/dL | 12.0-15.5 | Normal",
        "Hemoglobin | 15.6 | g/dL | 12.0-15.5 | High",
        "Hemoglobin | 11.9 | g/dL | 12.0-15.5 | Low",
    ],
)
def test_accepts_a_flag_consistent_with_the_reports_own_range(replacement: str) -> None:
    report = TEXT.replace("Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal", replacement)
    assert extract_cbc_report(report).results[0].report_flag == replacement.rsplit("| ", 1)[1]


@pytest.mark.parametrize("raw_value", ["1_3.4", "1.34E+1", "1.34e1", "+13.4", "13.", ".5", "13,4", "1,013.4", " 13.4x", "0x0D", "\u0661\u0663.\u0664"])
def test_rejects_value_spellings_that_are_not_plain_decimals(raw_value: str) -> None:
    report = TEXT.replace("Hemoglobin | 13.4 |", f"Hemoglobin | {raw_value} |")
    with pytest.raises(ReportValidationError, match="non-numeric"):
        extract_cbc_report(report)


@pytest.mark.parametrize("raw_value", ["13.4", "13", "013.40"])
def test_accepts_plain_decimal_values(raw_value: str) -> None:
    report = TEXT.replace("Hemoglobin | 13.4 |", f"Hemoglobin | {raw_value} |")
    assert extract_cbc_report(report).results[0].value == Decimal(raw_value)


def test_rejects_unsupported_rows_and_duplicate_header() -> None:
    with pytest.raises(ReportValidationError, match="unsupported CBC test"):
        extract_cbc_report(TEXT + "RBC | 4.2 | 10^12/L | 4.0-5.0 | Normal\n")
    with pytest.raises(ReportValidationError, match="appears more than once"):
        extract_cbc_report(TEXT + "\nTest | Value | Unit | Reference Interval | Flag\n")


def test_pdf_rejects_invalid_base64_and_oversized_encoded_payload() -> None:
    with pytest.raises(HTTPException, match="valid base64"):
        extract_synthetic_cbc_pdf(SyntheticCbcPdfExtractionRequest(file_name="x.pdf", pdf_base64="%%%"))
    with pytest.raises(HTTPException) as error:
        extract_synthetic_cbc_pdf(SyntheticCbcPdfExtractionRequest(file_name="x.pdf", pdf_base64="A" * (MAX_SYNTHETIC_PDF_BASE64_CHARACTERS + 1)))
    assert error.value.status_code == 413
    with pytest.raises(HTTPException, match="could not be opened safely"):
        extract_synthetic_cbc_pdf(SyntheticCbcPdfExtractionRequest(file_name="x.pdf", pdf_base64="YWJj"))


def test_pdf_and_text_interpretation_have_matching_output() -> None:
    document = fitz.open(); page = document.new_page()
    for index, line in enumerate(TEXT.splitlines()): page.insert_text((72, 72 + index * 18), line, fontsize=11)
    encoded = base64.b64encode(document.tobytes()).decode("ascii"); document.close()
    from mark1.api import SyntheticCbcInterpretationRequest
    text_result = interpret_synthetic_cbc(SyntheticCbcInterpretationRequest(report_text=TEXT))
    pdf_result = interpret_synthetic_cbc_pdf(SyntheticCbcPdfInterpretationRequest(file_name="x.pdf", pdf_base64=encoded))
    assert text_result.model_dump() == pdf_result.model_dump()
