"""Coordinate-aware reader for a small, explicitly supported Indian CBC subset.

This module only locates rows in the PDF layout. Each row becomes a shared
``LabResult`` and is accepted or rejected by ``mark1.validation``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

import fitz

from ..pdf_extraction import PdfTextExtractionError, check_page_count
from ..schema import LabReport, LabResult
from ..validation import (
    FLAG_MAP,
    NUMBER,
    ReportValidationError,
    is_allowed_unit,
    normalize_flag,
    parse_reference_interval,
    validate_report,
    validate_result,
)

LABELS = {
    "hb": "Hemoglobin", "hemoglobin": "Hemoglobin", "hemoglobin hb": "Hemoglobin",
    "haemoglobin": "Hemoglobin", "haemoglobin hb": "Hemoglobin", "tlc": "WBC",
    "total wbc count": "WBC", "wbc count": "WBC", "wbc": "WBC",
    "total leucocyte count": "WBC", "total leukocyte count": "WBC",
    "white blood cell count": "WBC", "white blood cell count wbc": "WBC",
    "plt": "Platelets", "platelet count": "Platelets", "platelets": "Platelets",
    "rbc count": "Total RBC count", "total rbc count": "Total RBC count",
    "pcv": "Packed Cell Volume", "packed cell volume": "Packed Cell Volume",
    "hematocrit": "Packed Cell Volume", "hematocrit hct": "Packed Cell Volume",
    "mcv": "Mean Corpuscular Volume", "mean corpuscular volume": "Mean Corpuscular Volume",
    "mch": "Mean Corpuscular Hemoglobin", "mean corpuscular hemoglobin": "Mean Corpuscular Hemoglobin",
    "mchc": "Mean Corpuscular Hemoglobin Concentration",
    "mean corpuscular hemoglobin concentration": "Mean Corpuscular Hemoglobin Concentration",
    "rdw": "Red Cell Distribution Width", "neutrophils": "Neutrophils",
    "lymphocytes": "Lymphocytes", "eosinophils": "Eosinophils",
    "monocytes": "Monocytes", "basophils": "Basophils",
}
DOCUMENT_TYPE = "indian_cbc"
COLUMN_METHOD = "pymupdf_words_v2_columns"
DELIMITED_METHOD = "pymupdf_words_v2_delimited"
VALUE = re.compile(rf"^[+-]?{NUMBER}$")
HEADER_ALIASES = {
    "label": {"test", "test description", "investigation", "parameter", "test name"},
    "value": {"value", "result", "resultentry", "observed value", "result value"},
    "unit": {"unit", "units"},
    "interval": {
        "reference range", "reference interval", "biological reference interval",
        "biological reference range", "bio ref range", "normal range", "reference",
        "reference value",
    },
    "flag": {"flag", "remark"},
}


@dataclass(frozen=True)
class _WordRow:
    page_number: int
    words: tuple[tuple, ...]

    @property
    def y(self) -> float:
        return sum((word[1] + word[3]) / 2 for word in self.words) / len(self.words)

    @property
    def text(self) -> str:
        return " ".join(word[4] for word in self.words)

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return (min(w[0] for w in self.words), min(w[1] for w in self.words), max(w[2] for w in self.words), max(w[3] for w in self.words))


@dataclass(frozen=True)
class _TableLayout:
    header_y: float
    centers: dict[str, float]

    def column(self, x: float) -> str:
        return min(self.centers, key=lambda name: abs(self.centers[name] - x))


def extract_indian_cbc_pdf_bytes(pdf_bytes: bytes) -> LabReport:
    """Read a supported synthetic Indian CBC text-PDF into a validated ``LabReport``."""
    if not pdf_bytes:
        raise PdfTextExtractionError("The PDF is empty.")
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
            check_page_count(document)
            rows = _rows(document)
    except (fitz.FileDataError, RuntimeError) as error:
        raise PdfTextExtractionError("The PDF could not be opened safely.") from error

    layouts = _find_layouts(rows)
    if not layouts and not any("|" in row.text for row in rows):
        raise ReportValidationError("A recognizable CBC table header with result and reference columns was not found.")
    if layouts:
        indicators = sum(
            _canonical_label(" ".join(word[4] for word in _words_by_column(row, layout).get("label", []))) is not None
            for row in rows
            if (layout := layouts.get(row.page_number)) is not None and row.y > layout.header_y
        )
    else:
        indicators = sum(
            _canonical_label(row.text.split("|", 1)[0].strip()) is not None
            for row in rows if "|" in row.text
        )
    if indicators < 3:
        raise ReportValidationError("The document is not a sufficiently supported CBC layout.")

    results = []
    for row in rows:
        if not layouts:
            result = _parse_delimited_row(row) if "|" in row.text else None
            if result is not None:
                results.append(result)
            continue
        layout = layouts.get(row.page_number)
        if layout is None or row.y <= layout.header_y:
            continue
        result = _parse_delimited_row(row) if "|" in row.text else _parse_row(row, layout)
        if result is not None:
            results.append(result)
    if len(results) < 3:
        raise ReportValidationError("CBC row associations are ambiguous or incomplete; manual confirmation is required.")
    return validate_report(
        LabReport(document_type=DOCUMENT_TYPE, laboratory_name=_laboratory_name(rows), results=results)
    )


def _rows(document: fitz.Document) -> list[_WordRow]:
    rows: list[_WordRow] = []
    for page_number, page in enumerate(document, 1):
        page_rows: list[list[tuple]] = []
        for word in sorted(page.get_text("words"), key=lambda item: ((item[1] + item[3]) / 2, item[0])):
            center_y = (word[1] + word[3]) / 2
            if not page_rows or abs(center_y - sum((w[1] + w[3]) / 2 for w in page_rows[-1]) / len(page_rows[-1])) > 3:
                page_rows.append([word])
            else:
                page_rows[-1].append(word)
        rows.extend(_WordRow(page_number, tuple(sorted(group, key=lambda item: item[0]))) for group in page_rows)
    return rows


def _normalized_words(row: _WordRow) -> list[str]:
    return [re.sub(r"[^a-z]+", " ", word[4].casefold()).strip() for word in row.words]


def _normalize_label(label: str) -> str:
    """Normalize punctuation and case while preserving exact phrase boundaries."""
    return " ".join(re.findall(r"[a-z0-9]+", label.casefold()))


def _canonical_label(label: str) -> str | None:
    """Map only a complete, explicitly supported test label."""
    return LABELS.get(_normalize_label(label))


def _header_centers(
    row: _WordRow,
    aliases: set[str],
    all_aliases: list[set[str]] | None = None,
) -> list[float]:
    normalized_pairs = [(token, index) for index, token in enumerate(_normalized_words(row)) if token]
    normalized = [token for token, _ in normalized_pairs]
    matches: list[tuple[int, int, float]] = []
    for alias in aliases:
        parts = _normalize_label(alias).split()
        for start in range(len(normalized) - len(parts) + 1):
            if normalized[start:start + len(parts)] != parts:
                continue
            indexes = [normalized_pairs[i][1] for i in range(start, start + len(parts))]
            center = sum((row.words[i][0] + row.words[i][2]) / 2 for i in indexes) / len(indexes)
            matches.append((start, start + len(parts), center))

    # Find full header phrases across all columns too. For example, "VALUE"
    # inside "REFERENCE VALUE" belongs to the reference column, not a second
    # result column.
    phrase_spans: list[tuple[int, int]] = []
    for category_aliases in all_aliases or [aliases]:
        for alias in category_aliases:
            parts = _normalize_label(alias).split()
            if len(parts) < 2:
                continue
            for start in range(len(normalized) - len(parts) + 1):
                if normalized[start:start + len(parts)] == parts:
                    phrase_spans.append((start, start + len(parts)))

    matches = [
        match for match in matches
        if not any(
            start <= match[0] and end >= match[1]
            and (end - start) > (match[1] - match[0])
            for start, end in phrase_spans
        )
    ]
    centers: list[float] = []
    for _, _, center in sorted(matches, key=lambda item: item[2]):
        if not centers or abs(center - centers[-1]) > 3:
            centers.append(center)
    return centers


def _find_layouts(rows: list[_WordRow]) -> dict[int, _TableLayout]:
    layouts = {}
    for row in rows:
        centers: dict[str, float] = {}
        ambiguous_header = False
        for column, aliases in HEADER_ALIASES.items():
            found = _header_centers(row, aliases, list(HEADER_ALIASES.values()))
            if len(found) > 1:
                ambiguous_header = True
                break
            if found:
                centers[column] = found[0]
        if not ambiguous_header and {"label", "value", "interval"}.issubset(centers):
            if "unit" not in centers:
                centers["unit"] = (centers["value"] + centers["interval"]) / 2
            layouts[row.page_number] = _TableLayout(row.y, centers)
    return layouts


def _parse_interval(text: str) -> tuple[str, str | None] | None:
    """Return a complete two-bound interval and an optional adjacent flag."""
    tokens = text.split()
    flags = [token for token in tokens if token.casefold() in FLAG_MAP]
    if len(flags) > 1:
        return None
    flag = flags[0] if flags else None
    if flag:
        if tokens[0].casefold() == flag.casefold():
            tokens = tokens[1:]
        elif tokens[-1].casefold() == flag.casefold():
            tokens = tokens[:-1]
        else:
            return None
    interval = " ".join(tokens).strip()
    try:
        parse_reference_interval(interval)
    except ReportValidationError:
        return None
    return interval, flag


def _unit_tokens(words: list[tuple], canonical: str) -> list[str]:
    ordered = sorted(words, key=lambda item: item[0])
    tokens: list[str] = []
    consumed: set[int] = set()
    # PyMuPDF may separate a slash-prefixed denominator into a second word.
    for index, (first, second) in enumerate(zip(ordered, ordered[1:], strict=False)):
        combined = f"{first[4]}{second[4]}"
        if is_allowed_unit(combined, canonical):
            tokens.append(combined)
            consumed.update({index, index + 1})
    tokens.extend(
        word[4] for index, word in enumerate(ordered)
        if index not in consumed and is_allowed_unit(word[4], canonical)
    )
    return tokens


def _words_by_column(row: _WordRow, layout: _TableLayout) -> dict[str, list[tuple]]:
    column_words: dict[str, list[tuple]] = {}
    for word in row.words:
        word_center_x = (word[0] + word[2]) / 2
        column_words.setdefault(layout.column(word_center_x), []).append(word)
    return column_words


def _parse_row(row: _WordRow, layout: _TableLayout) -> LabResult | None:
    column_words = _words_by_column(row, layout)
    cells = {name: " ".join(word[4] for word in sorted(words, key=lambda item: item[0])) for name, words in column_words.items()}
    label_cell = cells.get("label", "")
    canonical = _canonical_label(label_cell)
    if canonical is None:
        return None
    label_words = column_words["label"]
    original_label = " ".join(word[4] for word in label_words).strip()

    numeric = [word for word in column_words.get("value", []) if VALUE.fullmatch(word[4])]
    if len(numeric) != 1:
        return None
    value = numeric[0][4]
    interval_cell = cells.get("interval", "")
    parsed_interval = _parse_interval(interval_cell)
    if parsed_interval is None:
        return None
    interval, interval_flag = parsed_interval

    flag_words = [word[4] for word in column_words.get("flag", [])]
    flag_words.extend(word[4] for word in column_words.get("value", []) if word is not numeric[0])
    flags = [word for word in flag_words if word.casefold() in FLAG_MAP]
    if interval_flag:
        flags.append(interval_flag)
    if len(flags) > 1:
        return None
    flag = flags[0] if flags else None

    units = _unit_tokens(column_words.get("unit", []), canonical)
    if not units:
        units = _unit_tokens(list(row.words), canonical)
    if len(units) != 1:
        return None
    unit = units[0]
    return _lab_result(row, canonical, original_label, value, unit, interval, flag, COLUMN_METHOD)


def _parse_delimited_row(row: _WordRow) -> LabResult | None:
    cells = [cell.strip() for cell in row.text.split("|") if cell.strip()]
    if len(cells) != 5:
        return None
    label, value, unit, interval, flag = cells
    canonical = _canonical_label(label)
    parsed_interval = _parse_interval(interval)
    if canonical is None or not VALUE.fullmatch(value) or not is_allowed_unit(unit, canonical) or parsed_interval is None:
        return None
    if flag.casefold() not in FLAG_MAP:
        return None
    parsed_range, interval_flag = parsed_interval
    if interval_flag:
        return None
    return _lab_result(row, canonical, label, value, unit, parsed_range, flag, DELIMITED_METHOD)


def _lab_result(
    row: _WordRow,
    canonical: str,
    original_label: str,
    value: str,
    unit: str,
    interval: str,
    flag: str | None,
    method: str,
) -> LabResult:
    """Build a shared result from one located row and apply the shared row rules."""
    low, high = parse_reference_interval(interval)
    return validate_result(
        LabResult(
            canonical_test_name=canonical,
            original_label=original_label,
            value=Decimal(value.replace(",", "")),
            original_value_text=value,
            unit=unit,
            reference_interval=interval,
            reference_low=low,
            reference_high=high,
            report_flag=flag,
            normalized_flag=normalize_flag(flag) if flag else None,
            page_number=row.page_number,
            source_text=row.text,
            source_bbox=row.bbox,
            extraction_method=method,
        )
    )


LABORATORY_NAME_LINES = 3


def _laboratory_name(rows: list[_WordRow]) -> str | None:
    """Take the laboratory name only from the letterhead.

    Only the first three lines of page 1 are considered, and a line with any
    digit is skipped: addresses, phone numbers, registration numbers and
    patient banners are not laboratory names.
    """
    letterhead = [row for row in rows if row.page_number == 1][:LABORATORY_NAME_LINES]
    return next(
        (
            row.text for row in letterhead
            if "laboratory" in row.text.casefold() and not any(character.isdigit() for character in row.text)
        ),
        None,
    )
