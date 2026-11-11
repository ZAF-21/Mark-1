import fitz

from mark1.indian_cbc import extract_indian_cbc_pdf_bytes
from mark1.indian_cbc.extraction import to_legacy_cbc


def _pdf_bytes() -> bytes:
    document = fitz.open(); page = document.new_page()
    lines = ["Example Diagnostic Laboratory", "Complete Blood Count", "Hb | 13.4 | g/dL | 12.0-15.5 | Normal", "TLC | 6.8 | 10^9/L | 4.0-11.0 | Normal", "PLT | 245 | 10^9/L | 150-450 | Normal", "Neutrophils | 60 | % | 40-80 | Normal"]
    for index, line in enumerate(lines): page.insert_text((72, 72 + index * 18), line, fontsize=11)
    data = document.tobytes(); document.close(); return data


def test_extracts_normalizes_and_preserves_indian_style_rows() -> None:
    report = extract_indian_cbc_pdf_bytes(_pdf_bytes())
    assert {item.canonical_test_name for item in report.results} >= {"Hemoglobin", "WBC", "Platelets", "Neutrophils"}
    item = next(item for item in report.results if item.canonical_test_name == "Hemoglobin")
    assert item.original_label == "Hb" and item.extraction_confidence == 0.95


def test_adapts_confident_core_fields_to_existing_interpreter_contract() -> None:
    assert [item.test_name for item in to_legacy_cbc(extract_indian_cbc_pdf_bytes(_pdf_bytes())).results] == ["Hemoglobin", "WBC", "Platelets"]
