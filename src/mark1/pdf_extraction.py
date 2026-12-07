"""Text extraction from synthetic, text-based PDFs only.

Scanned PDFs and images require a separately validated OCR workflow. This
module rejects them rather than attempting to infer laboratory values.
"""

from __future__ import annotations

from pathlib import Path

import fitz

from .cbc import extract_cbc_report
from .schema import LabReport

MAX_PDF_PAGES = 10


class PdfTextExtractionError(ValueError):
    """Raised when a PDF cannot provide trustworthy machine-readable text."""


def check_page_count(document: fitz.Document) -> None:
    """Refuse documents over the page cap before any page content is read.

    Opening a PDF only reads its cross-reference table; page text is not parsed
    until a page is loaded. Callers must run this check before touching pages.
    """
    if document.page_count > MAX_PDF_PAGES:
        raise PdfTextExtractionError(
            f"The PDF has more than {MAX_PDF_PAGES} pages. Provide a CBC report of "
            f"{MAX_PDF_PAGES} pages or fewer."
        )


def extract_text_from_pdf(path: Path) -> str:
    """Return selectable text from a PDF or explain why extraction is unsafe.

    This does not perform OCR. A PDF with no extractable text is treated as an
    unsupported image-only or scanned document, not as an empty laboratory
    report.
    """
    if path.suffix.lower() != ".pdf":
        raise PdfTextExtractionError("Only PDF files are supported by this extractor.")

    try:
        with fitz.open(path) as document:
            return _extract_text_from_document(document)
    except (fitz.FileDataError, OSError, RuntimeError) as error:
        raise PdfTextExtractionError(
            "The PDF could not be opened safely. Provide a valid, text-based PDF."
        ) from error


def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    """Return selectable text from in-memory PDF bytes without storing them."""
    if not pdf_bytes:
        raise PdfTextExtractionError("The PDF is empty.")

    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
            return _extract_text_from_document(document)
    except (fitz.FileDataError, OSError, RuntimeError) as error:
        raise PdfTextExtractionError(
            "The PDF could not be opened safely. Provide a valid, text-based PDF."
        ) from error


def _extract_text_from_document(document: fitz.Document) -> str:
    check_page_count(document)
    page_text = [page.get_text("text").strip() for page in document]
    text = "\n".join(fragment for fragment in page_text if fragment).strip()
    if not text:
        raise PdfTextExtractionError(
            "No machine-readable text was found. Image-only or scanned PDFs are "
            "not supported until OCR is separately validated."
        )
    return text


def extract_cbc_report_from_pdf(path: Path) -> LabReport:
    """Extract the approved synthetic CBC layout from a text-based PDF.

    The parsed output remains source-limited: this function does not assess
    clinical significance, alter reference intervals, or add interpretation.
    """
    return extract_cbc_report(extract_text_from_pdf(path), extraction_method="pymupdf_text_v1")


def extract_cbc_report_from_pdf_bytes(pdf_bytes: bytes) -> LabReport:
    """Extract the supported synthetic CBC layout from PDF bytes in memory."""
    return extract_cbc_report(extract_text_from_pdf_bytes(pdf_bytes), extraction_method="pymupdf_text_v1")
