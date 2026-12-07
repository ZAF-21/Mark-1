from __future__ import annotations

import fitz
import pytest

from mark1.indian_cbc.extraction import extract_indian_cbc_pdf_bytes
from mark1.pdf_extraction import (
    MAX_PDF_PAGES,
    PdfTextExtractionError,
    extract_text_from_pdf_bytes,
)


def _blank_text_pdf(pages: int) -> bytes:
    document = fitz.open()
    for number in range(pages):
        document.new_page().insert_text((72, 72), f"Synthetic page {number + 1}", fontsize=11)
    data = document.tobytes()
    document.close()
    return data


def test_text_reader_rejects_pdfs_over_the_page_cap() -> None:
    with pytest.raises(PdfTextExtractionError, match=f"more than {MAX_PDF_PAGES} pages"):
        extract_text_from_pdf_bytes(_blank_text_pdf(MAX_PDF_PAGES + 1))


def test_text_reader_accepts_a_pdf_at_the_page_cap() -> None:
    text = extract_text_from_pdf_bytes(_blank_text_pdf(MAX_PDF_PAGES))
    assert f"Synthetic page {MAX_PDF_PAGES}" in text


def test_indian_reader_rejects_pdfs_over_the_page_cap() -> None:
    with pytest.raises(PdfTextExtractionError, match=f"more than {MAX_PDF_PAGES} pages"):
        extract_indian_cbc_pdf_bytes(_blank_text_pdf(MAX_PDF_PAGES + 1))


def test_page_cap_is_checked_before_any_page_is_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    oversized = _blank_text_pdf(MAX_PDF_PAGES + 1)
    loaded: list[int] = []
    original = fitz.Document.load_page

    def recording_load_page(self: fitz.Document, *args: object, **kwargs: object) -> fitz.Page:
        loaded.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(fitz.Document, "load_page", recording_load_page)
    with pytest.raises(PdfTextExtractionError):
        extract_text_from_pdf_bytes(oversized)
    with pytest.raises(PdfTextExtractionError):
        extract_indian_cbc_pdf_bytes(oversized)
    assert loaded == []
