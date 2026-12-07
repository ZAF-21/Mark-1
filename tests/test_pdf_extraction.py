from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from mark1 import PdfTextExtractionError, ReportValidationError, extract_cbc_report_from_pdf


FIXTURE_TEXT = (Path(__file__).parent / "fixtures" / "synthetic_cbc.txt").read_text(
    encoding="utf-8"
)


def write_synthetic_pdf(path: Path, text: str) -> None:
    """Create a test-only text PDF without storing a PDF fixture in Git."""
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(text.splitlines()):
        page.insert_text((72, 72 + index * 18), line, fontsize=11)
    document.save(path)
    document.close()


def test_extracts_the_supported_synthetic_cbc_from_a_text_pdf(tmp_path: Path) -> None:
    path = tmp_path / "synthetic_cbc.pdf"
    write_synthetic_pdf(path, FIXTURE_TEXT)

    report = extract_cbc_report_from_pdf(path)

    assert report.laboratory_name == "Example Diagnostic Laboratory"
    assert [result.canonical_test_name for result in report.results] == [
        "Hemoglobin",
        "WBC",
        "Platelets",
    ]
    assert report.results[1].reference_interval == "4.0-11.0"
    assert report.results[1].extraction_method == "pymupdf_text_v1"


def test_rejects_an_image_only_or_empty_pdf_without_attempting_ocr(tmp_path: Path) -> None:
    path = tmp_path / "image_only.pdf"
    document = fitz.open()
    document.new_page()
    document.save(path)
    document.close()

    with pytest.raises(PdfTextExtractionError, match="No machine-readable text"):
        extract_cbc_report_from_pdf(path)


def test_rejects_a_text_pdf_that_does_not_match_the_supported_cbc_layout(
    tmp_path: Path,
) -> None:
    path = tmp_path / "unsupported.pdf"
    write_synthetic_pdf(path, "Unstructured laboratory note")

    with pytest.raises(ReportValidationError, match="supported CBC table header"):
        extract_cbc_report_from_pdf(path)


def test_rejects_non_pdf_paths(tmp_path: Path) -> None:
    path = tmp_path / "not_a_pdf.txt"
    path.write_text(FIXTURE_TEXT, encoding="utf-8")

    with pytest.raises(PdfTextExtractionError, match="Only PDF files"):
        extract_cbc_report_from_pdf(path)
