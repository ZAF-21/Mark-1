"""Generate the synthetic Indian-style CBC benchmark PDFs and their expected JSON.

Every case below is hand-written: the printed rows *are* the labels, so the
expected ``LabReport`` for each PDF is exactly what a correct reader should
return. Nothing here comes from a real report or a real person; names, ages,
phone numbers and IDs are invented and every page says it is synthetic.

Writes, for each case id:

* ``tests/benchmark/reports/<case_id>.pdf``
* ``tests/benchmark/expected/<case_id>.json``  (a ``LabReport``)
* ``tests/benchmark/meta/<case_id>.json``      (patient details to check for
  leaks, the expected outcome, and what the case covers)

Output is deterministic, so re-running it on an unchanged script leaves the
files byte-for-byte identical. Only the case ids defined here are written.

Run from the repository root: ``python scripts/make_benchmark_pdfs.py``.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mark1.schema import LabReport, LabResult  # noqa: E402

BENCHMARK_DIR = ROOT / "tests" / "benchmark"
FLAG_NAMES = {"L": "Low", "LOW": "Low", "H": "High", "HIGH": "High", "NORMAL": "Normal", "BORDERLINE": "Borderline"}
SYNTHETIC_NOTICE = "SYNTHETIC BENCHMARK DOCUMENT - NOT A REAL PATIENT OR REAL LABORATORY"
METHODS = {
    "Hemoglobin": "Photometry", "Total RBC count": "Impedance", "Packed Cell Volume": "Calculated",
    "Mean Corpuscular Volume": "Calculated", "Mean Corpuscular Hemoglobin": "Calculated",
    "Mean Corpuscular Hemoglobin Concentration": "Calculated", "Red Cell Distribution Width": "Calculated",
    "WBC": "Impedance", "Platelets": "Impedance",
}

PAGE_WIDTH, PAGE_HEIGHT = 595, 842
ROW_STEP = 18


@dataclass(frozen=True)
class Row:
    """One printed result row, as a person reading the report would label it."""

    canonical: str
    label: str
    value: str
    unit: str
    interval: str
    flag: str | None = None
    previous: str = ""


@dataclass(frozen=True)
class Column:
    kind: str  # label, value, value_flag, value_unit, unit, interval, interval_flag, interval_unit, flag, method, specimen, previous
    header: str
    x: float


@dataclass(frozen=True)
class Patient:
    name: str
    age_sex: str
    phone: str
    patient_id: str
    referred_by: str = "Self"
    address: str | None = None

    def details(self) -> list[str]:
        """Strings that must never appear in any reader output."""
        first, *_, last = self.name.split()
        values = [self.name, first, last, self.age_sex, self.phone, self.phone.replace(" ", ""), self.patient_id]
        if self.address:
            values.append(self.address)
        return values


@dataclass
class Case:
    case_id: str
    description: str
    covers: list[str]
    lab_name: str
    lab_address: str
    patient: Patient
    columns: list[Column]
    rows: list[Row]
    rows_on_page_1: int | None = None  # split the table onto page 2 after this many rows
    repeat_header_on_page_2: bool = True
    banner_style: str = "two_column"  # or "stacked", or "collected_at"
    expected_rejected_rows: list[str] = field(default_factory=list)
    expected_report_outcome: str = "accepted"
    fontsize: float = 9


# Reusable row sets -----------------------------------------------------------------

def _rbc_indices(flags: dict[str, str] | None = None) -> list[Row]:
    flags = flags or {}
    return [
        Row("Total RBC count", "Total RBC Count", "4.62", "mill/cumm", "3.8-4.8", flags.get("rbc")),
        Row("Packed Cell Volume", "PCV", "41.2", "%", "36-46", flags.get("pcv")),
        Row("Mean Corpuscular Volume", "MCV", "89.2", "fL", "83-101", flags.get("mcv")),
        Row("Mean Corpuscular Hemoglobin", "MCH", "29.4", "pg", "27-32", flags.get("mch")),
        Row("Mean Corpuscular Hemoglobin Concentration", "MCHC", "33.0", "g/dL", "31.5-34.5", flags.get("mchc")),
        Row("Red Cell Distribution Width", "RDW", "13.1", "%", "11.6-14.0", flags.get("rdw")),
    ]


def _differential(flags: dict[str, str] | None = None) -> list[Row]:
    flags = flags or {}
    return [
        Row("Neutrophils", "Neutrophils", "62", "%", "40-80", flags.get("neut")),
        Row("Lymphocytes", "Lymphocytes", "29", "%", "20-40", flags.get("lymph")),
        Row("Eosinophils", "Eosinophils", "4", "%", "1-6", flags.get("eos")),
        Row("Monocytes", "Monocytes", "5", "%", "2-10", flags.get("mono")),
        Row("Basophils", "Basophils", "0", "%", "0-2", flags.get("baso")),
    ]


CASES: list[Case] = [
    Case(
        "c01_3col_unit_with_value",
        "Three columns; the unit is printed after the value and the flag after the range.",
        ["3 columns", "unit beside value", "flag beside range", "g/dL", "/cumm", "lakhs/cumm", "12-15.5", "4,000-11,000"],
        "Arogya Synthetic Diagnostic Laboratory", "12 Example Road, Sample Nagar, Pune 411000",
        Patient("Ananya Kulkarni", "34 Years / Female", "+91 90000 10001", "SYN-PID-1001"),
        [Column("label", "Test", 40), Column("value_unit", "Result", 250), Column("interval_flag", "Reference Range", 400)],
        [
            Row("Hemoglobin", "Hemoglobin", "10.8", "g/dL", "12-15.5", "L"),
            Row("WBC", "Total WBC Count", "7,800", "/cumm", "4,000-11,000"),
            Row("Platelets", "Platelet Count", "2.6", "lakhs/cumm", "1.5-4.5"),
        ],
    ),
    Case(
        "c02_3col_unit_with_range",
        "Three columns; the flag is printed after the value and the unit after the range.",
        ["3 columns", "unit beside range", "flag beside value", "gm%", "/cumm", "lakhs/cumm", "150 to 450 style range"],
        "Kaveri Synthetic Pathology Laboratory", "4 Test Lane, Demo Layout, Bengaluru 560000",
        Patient("Rohan Iyengar", "41 Yrs / Male", "+91 90000 10002", "SYN-PID-1002"),
        [Column("label", "Investigation", 40), Column("value_flag", "Result", 250), Column("interval_unit", "Normal Range", 380)],
        [
            Row("Hemoglobin", "Haemoglobin", "17.9", "gm%", "13-17", "H"),
            Row("WBC", "Total Leucocyte Count", "9200", "/cumm", "4000-11000"),
            Row("Platelets", "Platelet Count", "1.2", "lakhs/cumm", "1.5 to 4.5", "L"),
        ],
    ),
    Case(
        "c03_4col_flag_beside_value",
        "Four columns with the flag beside the value; WBC and platelets in 10^3/uL.",
        ["4 columns", "flag beside value", "g/dL", "10^3/uL", "12.0 - 15.5 style range"],
        "Ganga Synthetic Diagnostics Laboratory", "88 Placeholder Marg, Fictional Colony, Lucknow 226000",
        Patient("Meera Saxena", "29 Y / F", "+91 90000 10003", "SYN-PID-1003"),
        [Column("label", "Test Name", 40), Column("value_flag", "Result", 230), Column("unit", "Unit", 320),
         Column("interval", "Biological Reference Interval", 400)],
        [
            Row("Hemoglobin", "Hemoglobin (Hb)", "11.2", "g/dL", "12.0 - 15.5", "L"),
            *_rbc_indices(),
            Row("WBC", "Total WBC Count", "12.4", "10^3/uL", "4.0 - 11.0", "H"),
            Row("Platelets", "Platelet Count", "310", "10^3/uL", "150 - 450"),
        ],
    ),
    Case(
        "c04_4col_flag_beside_range",
        "Four columns with the flag printed after the reference range.",
        ["4 columns", "flag beside range", "gm%", "/cumm", "lakhs/cumm", "4,000-11,000", "150 to 450 style range"],
        "Narmada Synthetic Clinical Laboratory", "3 Mock Street, Example Ward, Indore 452000",
        Patient("Farhan Qureshi", "52 Years / Male", "+91 90000 10004", "SYN-PID-1004"),
        [Column("label", "Parameter", 40), Column("value", "Value", 240), Column("unit", "Units", 310),
         Column("interval_flag", "Reference Range", 400)],
        [
            Row("Hemoglobin", "Hb", "14.6", "gm%", "13-17"),
            Row("WBC", "TLC", "3,200", "/cumm", "4,000-11,000", "L"),
            Row("Platelets", "Platelet Count", "1.8", "lakhs/cumm", "1.5 to 4.5"),
            *_differential({"lymph": "H"})[:1],
            Row("Lymphocytes", "Lymphocytes", "46", "%", "20-40", "H"),
            *_differential()[2:],
        ],
    ),
    Case(
        "c05_5col_flag_column",
        "Five columns with a dedicated flag column holding words (High/Low/Normal).",
        ["5 columns", "flag column", "g/dL", "/cumm", "lakhs/cumm", "12.0 - 15.5 style range"],
        "Yamuna Synthetic Diagnostic Laboratory", "21 Sample Chowk, Testpur, Agra 282000",
        Patient("Sunita Bhandari", "63 Years / Female", "+91 90000 10005", "SYN-PID-1005"),
        [Column("label", "Test", 40), Column("value", "Result", 220), Column("flag", "Flag", 280),
         Column("unit", "Unit", 340), Column("interval", "Reference Range", 430)],
        [
            Row("Hemoglobin", "Hemoglobin", "13.1", "g/dL", "12.0 - 15.5", "Normal"),
            Row("Total RBC count", "Total RBC Count", "4.40", "mill/cumm", "3.8 - 4.8", "Normal"),
            Row("Packed Cell Volume", "PCV", "39.8", "%", "36 - 46", "Normal"),
            Row("Mean Corpuscular Volume", "MCV", "90.4", "fL", "83 - 101", "Normal"),
            Row("WBC", "Total WBC Count", "11,900", "/cumm", "4,000 - 11,000", "High"),
            *_differential({"neut": "Normal", "lymph": "Normal", "eos": "Normal", "mono": "Normal", "baso": "Normal"}),
            Row("Platelets", "Platelet Count", "1.1", "lakhs/cumm", "1.5 - 4.1", "Low"),
        ],
    ),
    Case(
        "c06_5col_remark_last",
        "Five columns, value then unit then range, with the flag in a trailing Remark column.",
        ["5 columns", "flag column", "g/dL", "/cumm", "12.0 - 15.5 style range", "150 to 450 style range"],
        "Godavari Synthetic Health Laboratory", "9 Specimen Road, Model Town, Nashik 422000",
        Patient("Vikram Deshpande", "38 Yrs / Male", "+91 90000 10006", "SYN-PID-1006"),
        [Column("label", "Investigation", 40), Column("value", "Observed Value", 220), Column("unit", "Unit", 300),
         Column("interval", "Biological Reference Interval", 370), Column("flag", "Remark", 520)],
        [
            Row("Hemoglobin", "Haemoglobin", "15.2", "g/dL", "13.0 - 17.0"),
            *_rbc_indices(),
            Row("WBC", "Total Leucocyte Count", "6400", "/cumm", "4000 - 11000"),
            Row("Platelets", "Platelet Count", "480", "10^9/L", "150 to 450", "H"),
        ],
    ),
    Case(
        "c07_7col_method_sample",
        "Seven columns, with Method and Sample columns after the reference range.",
        ["7 columns", "flag column", "g/dL", "/cumm", "lakhs/cumm", "12-15.5", "4,000-11,000"],
        "Sabarmati Synthetic Diagnostic Laboratory", "55 Dummy Society, Example Road, Ahmedabad 380000",
        Patient("Priya Raval", "27 Years / Female", "+91 90000 10007", "SYN-PID-1007"),
        [Column("label", "Test Description", 30), Column("value", "Result", 165), Column("flag", "Flag", 215),
         Column("unit", "Unit", 250), Column("interval", "Reference Range", 320),
         Column("method", "Method", 420), Column("specimen", "Sample", 500)],
        [
            Row("Hemoglobin", "Hemoglobin", "9.6", "g/dL", "12-15.5", "L"),
            Row("Total RBC count", "Total RBC Count", "3.9", "mill/cumm", "3.8-4.8"),
            Row("WBC", "Total WBC Count", "8,100", "/cumm", "4,000-11,000"),
            Row("Platelets", "Platelet Count", "2.2", "lakhs/cumm", "1.5-4.1"),
        ],
    ),
    Case(
        "c08_7col_previous_result",
        "Seven columns including a Previous Result column with its own numbers.",
        ["7 columns", "flag column", "g/dL", "10^3/uL", "12.0 - 15.5 style range", "150 to 450 style range"],
        "Krishna Synthetic Reference Laboratory", "7 Placeholder Street, Demo Nagar, Vijayawada 520000",
        Patient("Lakshmi Prasanna", "45 Years / Female", "+91 90000 10008", "SYN-PID-1008"),
        [Column("label", "Investigation", 30), Column("value", "Result", 160), Column("flag", "Flag", 205),
         Column("unit", "Unit", 240), Column("interval", "Bio Ref Range", 300),
         Column("previous", "Previous Result", 400), Column("method", "Method", 500)],
        [
            Row("Hemoglobin", "Hemoglobin", "12.6", "g/dL", "12.0 - 15.5", None, "11.9"),
            Row("WBC", "Total WBC Count", "5.6", "10^3/uL", "4.0 - 11.0", None, "6.1"),
            Row("Platelets", "Platelet Count", "140", "10^3/uL", "150 to 450", "L", "162"),
            Row("Mean Corpuscular Volume", "MCV", "84.0", "fL", "83 - 101", None, "85.2"),
        ],
    ),
    Case(
        "c09_two_pages_repeated_header",
        "Five-column table continuing onto page 2, which repeats the patient banner and the table header.",
        ["5 columns", "flag column", "page 2 continuation", "repeated header", "g/dL", "/cumm", "lakhs/cumm"],
        "Tapti Synthetic Diagnostic Laboratory", "16 Example Chawl, Fictional Galli, Surat 395000",
        Patient("Imran Shaikh", "57 Years / Male", "+91 90000 10009", "SYN-PID-1009",
                address="Flat 4B, Synthetic Heights, Demo Road, Surat"),
        [Column("label", "Test", 40), Column("value", "Result", 220), Column("flag", "Flag", 285),
         Column("unit", "Unit", 330), Column("interval", "Reference Range", 420)],
        [
            Row("Hemoglobin", "Hemoglobin", "12.1", "g/dL", "13.0-17.0", "L"),
            Row("Total RBC count", "Total RBC Count", "4.10", "mill/cumm", "4.5-5.5", "L"),
            *_rbc_indices()[1:],
            Row("WBC", "Total WBC Count", "10,200", "/cumm", "4,000-11,000"),
            *_differential({"eos": "H"})[:2],
            Row("Eosinophils", "Eosinophils", "9", "%", "1-6", "H"),
            *_differential()[3:],
            Row("Platelets", "Platelet Count", "3.4", "lakhs/cumm", "1.5-4.5"),
        ],
        rows_on_page_1=9,
        banner_style="stacked",
    ),
    Case(
        "c10_two_pages_no_header",
        "Four-column table whose last rows continue at the top of page 2 with no header repeated.",
        ["4 columns", "flag beside value", "page 2 continuation", "no repeated header", "gm%", "/cumm", "lakhs/cumm"],
        "Mahanadi Synthetic Pathology Laboratory", "2 Sample Square, Example Bazaar, Cuttack 753000",
        Patient("Debashish Mohanty", "49 Yrs / Male", "+91 90000 10010", "SYN-PID-1010"),
        [Column("label", "Test Name", 40), Column("value_flag", "Result", 230), Column("unit", "Unit", 310),
         Column("interval", "Reference Range", 400)],
        [
            Row("Hemoglobin", "Hemoglobin", "13.9", "gm%", "13-17"),
            *_rbc_indices(),
            *_differential(),
            Row("WBC", "Total WBC Count", "4,600", "/cumm", "4,000-11,000"),
            Row("Platelets", "Platelet Count", "4.9", "lakhs/cumm", "1.5-4.5", "H"),
        ],
        rows_on_page_1=11,
        repeat_header_on_page_2=False,
    ),
    Case(
        "c11_missing_flag",
        "Five-column flag layout where the low haemoglobin is printed without any flag.",
        ["5 columns", "flag column", "missing flag", "g/dL", "/cumm", "lakhs/cumm"],
        "Cauvery Synthetic Diagnostic Laboratory", "30 Mock Layout, Example Extension, Mysuru 570000",
        Patient("Divya Ramaswamy", "31 Years / Female", "+91 90000 10011", "SYN-PID-1011"),
        [Column("label", "Test", 40), Column("value", "Result", 220), Column("flag", "Flag", 285),
         Column("unit", "Unit", 330), Column("interval", "Reference Range", 420)],
        [
            Row("Hemoglobin", "Hemoglobin", "10.4", "g/dL", "12.0-15.5"),  # below range, flag deliberately absent
            Row("WBC", "Total WBC Count", "7,200", "/cumm", "4,000-11,000"),
            Row("Platelets", "Platelet Count", "2.8", "lakhs/cumm", "1.5-4.1"),
            *_differential(),
        ],
    ),
    Case(
        "c12_wrong_flag",
        "Five-column flag layout where haemoglobin inside its range is printed with an L flag.",
        ["5 columns", "flag column", "wrong flag", "g/dL", "/cumm", "lakhs/cumm"],
        "Brahmaputra Synthetic Diagnostic Laboratory", "11 Example Path, Sample Para, Guwahati 781000",
        Patient("Rituparna Baruah", "36 Years / Female", "+91 90000 10012", "SYN-PID-1012"),
        [Column("label", "Test", 40), Column("value", "Result", 220), Column("flag", "Flag", 285),
         Column("unit", "Unit", 330), Column("interval", "Reference Range", 420)],
        [
            Row("Hemoglobin", "Hemoglobin", "13.8", "g/dL", "12.0-15.5", "L"),  # contradicts its own range
            Row("WBC", "Total WBC Count", "6,900", "/cumm", "4,000-11,000"),
            Row("Platelets", "Platelet Count", "2.4", "lakhs/cumm", "1.5-4.1"),
        ],
        expected_rejected_rows=["Hemoglobin"],
        expected_report_outcome="rejected",
    ),
    Case(
        "c13_indian_digit_grouping",
        "Four-column flag-beside-value layout with lakh-style digit grouping (2,45,000).",
        ["4 columns", "flag beside value", "/cumm", "gm%", "Indian digit grouping"],
        "Tungabhadra Synthetic Laboratory", "5 Demo Cross, Example Halli, Hubballi 580000",
        Patient("Santosh Patil", "60 Years / Male", "+91 90000 10013", "SYN-PID-1013"),
        [Column("label", "Investigation", 40), Column("value_flag", "Result", 230), Column("unit", "Unit", 320),
         Column("interval", "Reference Range", 400)],
        [
            Row("Hemoglobin", "Hemoglobin", "13.2", "gm%", "13-17"),
            Row("WBC", "Total WBC Count", "8,400", "/cumm", "4,000-11,000"),
            Row("Platelets", "Platelet Count", "2,45,000", "/cumm", "1,50,000-4,50,000"),
        ],
    ),
    Case(
        "c14_collected_at_banner",
        "Four-column layout whose patient banner names the collecting laboratory on the patient's line.",
        ["4 columns", "flag beside range", "patient banner shares a line with the lab", "g/dL", "/cumm", "lakhs/cumm",
         "150 to 450 style range"],
        "Sindhu Synthetic Diagnostic Laboratory", "40 Placeholder Avenue, Demo Sector, Chandigarh 160000",
        Patient("Harpreet Gill", "44 Years / Female", "+91 90000 10014", "SYN-PID-1014"),
        [Column("label", "Test", 40), Column("value", "Result", 230), Column("unit", "Unit", 300),
         Column("interval_flag", "Reference Range", 400)],
        [
            Row("Hemoglobin", "Hemoglobin", "12.9", "g/dL", "12.0-15.5"),
            Row("WBC", "Total WBC Count", "11,600", "/cumm", "4,000-11,000", "H"),
            Row("Platelets", "Platelet Count", "1.6", "lakhs/cumm", "1.5 to 4.5"),
        ],
        banner_style="collected_at",
    ),
]


# Rendering ---------------------------------------------------------------------------

def _cell(column: Column, row: Row) -> str:
    flag = row.flag or ""
    texts = {
        "label": row.label,
        "value": row.value,
        "value_flag": f"{row.value} {flag}".strip(),
        "value_unit": f"{row.value} {row.unit}",
        "unit": row.unit,
        "interval": row.interval,
        "interval_flag": f"{row.interval} {flag}".strip(),
        "interval_unit": f"{row.interval} {row.unit}",
        "flag": flag,
        "method": METHODS.get(row.canonical, "Microscopy"),
        "specimen": "EDTA Blood",
        "previous": row.previous,
    }
    return texts[column.kind]


def _banner(page: pymupdf.Page, case: Case, page_number: int, page_count: int) -> float:
    """Draw the lab header, synthetic notice and patient banner; return the next free y."""
    p = case.patient
    page.insert_text((40, 40), case.lab_name, fontsize=14, fontname="hebo")
    page.insert_text((40, 54), case.lab_address, fontsize=8)
    page.insert_text((40, 66), SYNTHETIC_NOTICE, fontsize=7)
    page.draw_line((40, 72), (PAGE_WIDTH - 40, 72), width=0.6)
    if case.banner_style == "stacked":
        lines = [f"Patient Name : {p.name}", f"Age / Sex : {p.age_sex}", f"Mobile : {p.phone}",
                 f"Patient ID : {p.patient_id}", f"Ref. By : Dr. {p.referred_by}"]
        if p.address:
            lines.append(f"Address : {p.address}")
        lines.append("Sample : EDTA Whole Blood")
        y = 88
        for line in lines:
            page.insert_text((40, y), line, fontsize=9)
            y += 13
    else:
        left = [f"Name : {p.name}", f"Age / Sex : {p.age_sex}", f"Phone : {p.phone}"]
        if case.banner_style == "collected_at":
            right = [f"Collected at : {case.lab_name}", f"Patient ID : {p.patient_id}", "Ref. By : Self"]
        else:
            right = [f"Patient ID : {p.patient_id}", f"Ref. By : Dr. {p.referred_by}", "Sample : EDTA Whole Blood"]
        y = 88
        for lhs, rhs in zip(left, right):
            page.insert_text((40, y), lhs, fontsize=9)
            page.insert_text((300, y), rhs, fontsize=9)
            y += 13
    page.draw_line((40, y - 4), (PAGE_WIDTH - 40, y - 4), width=0.6)
    page.insert_text((PAGE_WIDTH - 110, PAGE_HEIGHT - 30), f"Page {page_number} of {page_count}", fontsize=8)
    page.insert_text((40, PAGE_HEIGHT - 30), "Synthetic benchmark document.", fontsize=7)
    return y + 14


def _table_header(page: pymupdf.Page, case: Case, y: float, continued: bool = False) -> float:
    title = "COMPLETE BLOOD COUNT (CBC)" + (" (continued)" if continued else "")
    page.insert_text((40, y), title, fontsize=11, fontname="hebo")
    y += 22
    for column in case.columns:
        page.insert_text((column.x, y), column.header, fontsize=case.fontsize, fontname="hebo")
    page.draw_line((40, y + 5), (PAGE_WIDTH - 40, y + 5), width=0.4)
    return y + ROW_STEP + 2


def _draw_rows(page: pymupdf.Page, case: Case, rows: list[Row], y: float) -> list[tuple[Row, float]]:
    placed = []
    for row in rows:
        for column in case.columns:
            text = _cell(column, row)
            if text:
                page.insert_text((column.x, y), text, fontsize=case.fontsize)
        placed.append((row, y))
        y += ROW_STEP
    return placed


def render(case: Case) -> tuple[bytes, list[tuple[Row, int]]]:
    """Return the PDF bytes and the page on which each row was printed."""
    split = case.rows_on_page_1 or len(case.rows)
    pages = [case.rows[:split]] + ([case.rows[split:]] if split < len(case.rows) else [])
    document = pymupdf.open()
    row_pages: list[tuple[Row, int]] = []
    for index, page_rows in enumerate(pages, 1):
        page = document.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        if index == 1 or case.repeat_header_on_page_2:
            y = _banner(page, case, index, len(pages))
            y = _table_header(page, case, y, continued=index > 1)
        else:
            page.insert_text((PAGE_WIDTH - 110, PAGE_HEIGHT - 30), f"Page {index} of {len(pages)}", fontsize=8)
            page.insert_text((40, PAGE_HEIGHT - 30), "Synthetic benchmark document.", fontsize=7)
            y = 60
        if index == 1 and len(pages) > 1:
            # Push the table to the bottom of page 1, as a long report would.
            y = max(y, PAGE_HEIGHT - 60 - ROW_STEP * len(page_rows))
        placed = _draw_rows(page, case, page_rows, y)
        row_pages.extend((row, index) for row, _ in placed)
        if index == len(pages):
            end_y = placed[-1][1] + ROW_STEP * 2
            page.insert_text((200, end_y), "*** End of Report ***", fontsize=9)
            page.insert_text((400, end_y + 30), "Dr. A. Example, MD (Pathology)", fontsize=8)
            page.insert_text((400, end_y + 41), "Consultant Pathologist (synthetic)", fontsize=7)
    document.set_metadata({})
    data = document.tobytes(garbage=3, deflate=True, no_new_id=True)
    document.close()
    return data, row_pages


def expected_report(case: Case, row_pages: list[tuple[Row, int]]) -> LabReport:
    results = []
    for row, page_number in row_pages:
        low, high = (Decimal(part.strip().replace(",", "")) for part in _split_interval(row.interval))
        results.append(
            LabResult(
                canonical_test_name=row.canonical,
                original_label=row.label,
                value=Decimal(row.value.replace(",", "")),
                original_value_text=row.value,
                unit=row.unit,
                reference_interval=row.interval,
                reference_low=low,
                reference_high=high,
                report_flag=row.flag,
                normalized_flag=FLAG_NAMES[row.flag.upper()] if row.flag else None,
                page_number=page_number,
                source_text=" ".join(text for column in case.columns if (text := _cell(column, row))),
                extraction_method="hand_labelled",
            )
        )
    return LabReport(document_type="indian_cbc", laboratory_name=case.lab_name, results=results)


def _split_interval(text: str) -> tuple[str, str]:
    for separator in (" to ", " - ", "-"):
        if separator in text:
            low, high = text.split(separator)
            return low, high
    raise ValueError(f"unlabelled interval {text!r}")


def meta(case: Case) -> dict:
    return {
        "case_id": case.case_id,
        "description": case.description,
        "covers": case.covers,
        "synthetic": True,
        "expected_report_outcome": case.expected_report_outcome,
        "expected_rejected_rows": case.expected_rejected_rows,
        "patient_details": case.patient.details(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=BENCHMARK_DIR, help="benchmark directory (default: tests/benchmark)")
    args = parser.parse_args(argv)
    for sub in ("reports", "expected", "meta"):
        (args.out / sub).mkdir(parents=True, exist_ok=True)
    for case in CASES:
        pdf, row_pages = render(case)
        (args.out / "reports" / f"{case.case_id}.pdf").write_bytes(pdf)
        report = expected_report(case, row_pages)
        (args.out / "expected" / f"{case.case_id}.json").write_text(
            report.model_dump_json(indent=2, exclude_none=False) + "\n", encoding="utf-8"
        )
        (args.out / "meta" / f"{case.case_id}.json").write_text(json.dumps(meta(case), indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(CASES)} cases to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
