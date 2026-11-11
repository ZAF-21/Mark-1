"""Coordinate-aware extraction for a small, explicitly supported Indian CBC subset."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

import fitz
from pydantic import BaseModel, Field

from ..cbc import CbcReport, CbcResult, ReportValidationError
from ..pdf_extraction import PdfTextExtractionError


LABELS = {
    "hb": "Hemoglobin", "hemoglobin": "Hemoglobin",
    "tlc": "WBC", "total wbc count": "WBC", "total leucocyte count": "WBC", "wbc": "WBC",
    "plt": "Platelets", "platelet count": "Platelets", "platelets": "Platelets",
    "rbc count": "Total RBC count", "total rbc count": "Total RBC count",
    "pcv": "Packed Cell Volume", "packed cell volume": "Packed Cell Volume", "hematocrit": "Packed Cell Volume",
    "mcv": "Mean Corpuscular Volume", "mch": "Mean Corpuscular Hemoglobin", "mchc": "Mean Corpuscular Hemoglobin Concentration", "rdw": "Red Cell Distribution Width",
    "neutrophils": "Neutrophils", "lymphocytes": "Lymphocytes", "eosinophils": "Eosinophils", "monocytes": "Monocytes", "basophils": "Basophils",
}
FLAG_MAP = {"l": "Low", "low": "Low", "h": "High", "high": "High", "normal": "Normal", "borderline": "Borderline"}
VALUE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
INTERVAL = re.compile(r"^\d+(?:\.\d+)?\s*(?:-|–|to)\s*\d+(?:\.\d+)?(?:\s*%?)$", re.I)


class IndianCbcResult(BaseModel):
    canonical_test_name: str
    original_label: str
    value: str
    original_unit: str
    original_reference_interval: str
    original_report_flag: str | None = None
    normalized_report_flag: str | None = None
    page_number: int
    source_text: str
    source_bbox: tuple[float, float, float, float]
    extraction_confidence: float = Field(ge=0, le=1)
    extraction_method: str = "pymupdf_words_v1"


class IndianCbcReport(BaseModel):
    schema_version: str = "indian-cbc-v1"
    document_type: str = "indian_cbc"
    laboratory_name: str | None = None
    results: list[IndianCbcResult]
    classification_confidence: float = Field(ge=0, le=1)
    parser: str = "indian_cbc_layout_v1"


def extract_indian_cbc_pdf_bytes(pdf_bytes: bytes) -> IndianCbcReport:
    if not pdf_bytes:
        raise PdfTextExtractionError("The PDF is empty.")
    try:
        document = fitz.open(stream=pdf_bytes, filetype="pdf")
    except (fitz.FileDataError, RuntimeError) as error:
        raise PdfTextExtractionError("The PDF could not be opened safely.") from error
    with document:
        rows = _rows(document)
    indicators = sum(any(key in text.casefold() for key in ("hemoglobin", "hb", "tlc", "wbc", "platelet", "plt")) for _, _, text, _ in rows)
    if indicators < 3:
        raise ReportValidationError("The document is not a sufficiently supported CBC layout.")
    results = [_parse_row(page, text, bbox) for page, _, text, bbox in rows]
    results = [result for result in results if result is not None]
    if len(results) < 3:
        raise ReportValidationError("CBC row associations are ambiguous or incomplete; manual confirmation is required.")
    names = {result.canonical_test_name for result in results}
    if not {"Hemoglobin", "WBC", "Platelets"}.issubset(names):
        raise ReportValidationError("The supported CBC core fields are incomplete; manual confirmation is required.")
    if len(names) != len(results):
        raise ReportValidationError("Duplicate canonical CBC parameters were found; manual confirmation is required.")
    return IndianCbcReport(laboratory_name=_laboratory_name(rows), results=results, classification_confidence=0.9)


def to_legacy_cbc(report: IndianCbcReport) -> CbcReport:
    """Adapt only confidently extracted core parameters to the legacy interpreter."""
    core = [item for item in report.results if item.canonical_test_name in {"Hemoglobin", "WBC", "Platelets"}]
    if any(item.extraction_confidence < 0.9 for item in core):
        raise ReportValidationError("CBC extraction confidence is insufficient for interpretation.")
    return CbcReport(report.laboratory_name or "Laboratory report", tuple(CbcResult(item.canonical_test_name, Decimal(item.value), item.original_unit, item.original_reference_interval, item.normalized_report_flag or "Normal", 0) for item in core))


def _rows(document: fitz.Document) -> list[tuple[int, float, str, tuple[float, float, float, float]]]:
    output = []
    for page_number, page in enumerate(document, 1):
        groups: dict[int, list[tuple]] = {}
        for word in page.get_text("words", sort=True): groups.setdefault(round(word[1] / 3), []).append(word)
        for words in groups.values():
            text = " ".join(word[4] for word in words)
            output.append((page_number, words[0][1], text, (words[0][0], min(w[1] for w in words), words[-1][2], max(w[3] for w in words))))
    return output


def _parse_row(page: int, text: str, bbox: tuple[float, float, float, float]) -> IndianCbcResult | None:
    cells = [cell.strip() for cell in re.split(r"\s*\|\s*|\t+| {2,}", text) if cell.strip()]
    label = next((cell for cell in cells if cell.casefold() in LABELS), None)
    if not label: return None
    value = next((cell for cell in cells if VALUE.fullmatch(cell)), None)
    interval = next((cell for cell in cells if INTERVAL.fullmatch(cell)), None)
    flag = next((cell for cell in cells if cell.casefold() in FLAG_MAP), None)
    unit_candidates = [cell for cell in cells if cell not in {label, value, interval, flag}]
    if not value or not interval or not unit_candidates: return None
    try:
        if not Decimal(value).is_finite(): return None
    except InvalidOperation: return None
    return IndianCbcResult(canonical_test_name=LABELS[label.casefold()], original_label=label, value=value, original_unit=unit_candidates[0], original_reference_interval=interval, original_report_flag=flag, normalized_report_flag=FLAG_MAP.get(flag.casefold()) if flag else None, page_number=page, source_text=text, source_bbox=bbox, extraction_confidence=0.95)


def _laboratory_name(rows: list[tuple[int, float, str, tuple[float, float, float, float]]]) -> str | None:
    return next((text for page, _, text, _ in rows if page == 1 and "laboratory" in text.casefold()), None)
