from decimal import Decimal

import fitz
import pytest

from mark1 import ReportValidationError

from mark1.indian_cbc import extract_indian_cbc_pdf_bytes
from mark1.interpretation import interpret_cbc


def _pdf_bytes() -> bytes:
    document = fitz.open(); page = document.new_page()
    lines = ["Example Diagnostic Laboratory", "Complete Blood Count", "Hb | 13.4 | g/dL | 12.0-15.5 | Normal", "TLC | 6.8 | 10^9/L | 4.0-11.0 | Normal", "PLT | 245 | 10^9/L | 150-450 | Normal", "Neutrophils | 60 | % | 40-80 | Normal"]
    for index, line in enumerate(lines): page.insert_text((72, 72 + index * 18), line, fontsize=11)
    data = document.tobytes(); document.close(); return data


def test_extracts_normalizes_and_preserves_indian_style_rows() -> None:
    report = extract_indian_cbc_pdf_bytes(_pdf_bytes())
    assert {item.canonical_test_name for item in report.results} >= {"Hemoglobin", "WBC", "Platelets", "Neutrophils"}
    item = next(item for item in report.results if item.canonical_test_name == "Hemoglobin")
    assert item.original_label == "Hb"


def test_interpreter_reads_the_indian_report_directly_and_explains_only_core_tests() -> None:
    report = extract_indian_cbc_pdf_bytes(_pdf_bytes())
    assert report.document_type == "indian_cbc"
    assert report.results[-1].canonical_test_name == "Neutrophils"
    result = interpret_cbc(report)
    assert result.important_findings == []
    assert "Neutrophils" not in result.overall_assessment


def _coordinate_pdf(
    rows: list[tuple[str, str, str, str]],
    headings: list[tuple[str, int]] | None = None,
    columns: tuple[int, int, int, int] = (50, 245, 345, 430),
    label_fontsize: float = 10,
) -> bytes:
    document = fitz.open()
    page = document.new_page(width=850, height=842)
    label_x, value_x, unit_x, interval_x = columns
    default_headings = [
        ("Investigation", label_x), ("Result", value_x),
        ("Unit", unit_x), ("Reference Range", interval_x),
    ]
    for label, x in headings or default_headings:
        page.insert_text((x, 60), label, fontsize=10)
    for index, (label, value, unit, interval) in enumerate(rows):
        y = 90 + index * 22
        page.insert_text((label_x, y), label, fontsize=label_fontsize)
        page.insert_text((value_x, y), value, fontsize=10)
        page.insert_text((unit_x, y), unit, fontsize=10)
        page.insert_text((interval_x, y), interval, fontsize=10)
    data = document.tobytes()
    document.close()
    return data


def _drlogy_header_pdf() -> bytes:
    document = fitz.open()
    page = document.new_page()
    headings = [
        ("TEST DESCRIPTION", 25), ("RESULT", 236), ("ENTRY", 276),
        ("FLAG", 342), ("BIO. REF. RANGE", 385), ("UNIT", 490),
    ]
    for label, x in headings:
        page.insert_text((x, 60), label, fontsize=10)
    rows = [
        ("Hemoglobin", "13.4", "g/dL", "12.0-15.5"),
        ("Total WBC Count", "6.8", "10^9/L", "4.0-11.0"),
        ("Platelet Count", "245", "10^9/L", "150-450"),
    ]
    for index, (label, value, unit, interval) in enumerate(rows):
        y = 90 + index * 22
        page.insert_text((28, y), label, fontsize=10)
        page.insert_text((236, y), value, fontsize=10)
        page.insert_text((385, y), interval, fontsize=10)
        page.insert_text((490, y), unit, fontsize=10)
    data = document.tobytes()
    document.close()
    return data


CORE_ROWS = [
    ("Hemoglobin", "16.1 H", "g/dL", "12.0-15.5"),
    ("Total WBC Count", "6.8", "10^9/L", "4.0-11.0"),
    ("Platelet Count", "120 L", "10^9/L", "150-450"),
]


def test_coordinate_columns_preserve_each_field_and_provenance() -> None:
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(CORE_ROWS))
    assert [item.canonical_test_name for item in report.results] == ["Hemoglobin", "WBC", "Platelets"]
    first, _, third = report.results
    assert (first.original_value_text, first.unit, first.reference_interval) == ("16.1", "g/dL", "12.0-15.5")
    assert first.report_flag == "H" and first.normalized_flag == "High"
    assert third.report_flag == "L" and third.normalized_flag == "Low"
    for item in report.results:
        assert item.page_number == 1
        assert item.source_text
        assert item.source_bbox[2] > item.source_bbox[0]
        assert item.extraction_method == "pymupdf_words_v2_columns"


def test_recognizes_synthetic_drlogy_style_abbreviated_range_header() -> None:
    report = extract_indian_cbc_pdf_bytes(_drlogy_header_pdf())
    assert [item.canonical_test_name for item in report.results] == ["Hemoglobin", "WBC", "Platelets"]
    assert report.results[0].reference_interval == "12.0-15.5"
    assert report.results[0].source_bbox[0] == 28


def test_rejects_missing_core_field_in_coordinate_layout() -> None:
    with pytest.raises(ReportValidationError, match="sufficiently supported|ambiguous or incomplete|core fields are incomplete"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(CORE_ROWS[1:]))


def test_rejects_ambiguous_multiple_values_in_result_column() -> None:
    rows = [("Hemoglobin", "13.4 14.1", "g/dL", "12.0-15.5"), *CORE_ROWS[1:]]
    with pytest.raises(ReportValidationError, match="ambiguous or incomplete"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


@pytest.mark.parametrize(
    "rows",
    [
        [("Hemoglobin", "bad", "g/dL", "12.0-15.5"), *CORE_ROWS[1:]],
        [("Hemoglobin", "13.4", "unknown", "12.0-15.5"), *CORE_ROWS[1:]],
        [("Hemoglobin", "13.4", "g/dL", "not a range"), *CORE_ROWS[1:]],
    ],
)
def test_rejects_malformed_value_unit_or_reference_range(rows: list[tuple[str, str, str, str]]) -> None:
    with pytest.raises(ReportValidationError, match="ambiguous or incomplete"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


@pytest.mark.parametrize(
    "rows",
    [
        [
            ("Haemoglobin", "13.4", "g/dL", "12.0-15.5"),
            ("Total Leucocyte Count", "6.8", "10^9/L", "4.0-11.0"),
            ("Platelet Count", "245", "10^9/L", "150-450"),
        ],
        [
            ("Hemoglobin (Hb)", "13.4", "g/dL", "12.0-15.5"),
            ("Total Leukocyte Count", "6.8", "10^9/L", "4.0-11.0"),
            ("Platelet Count", "245", "10^9/L", "150-450"),
        ],
    ],
)
def test_maps_confirmed_indian_label_variants(rows: list[tuple[str, str, str, str]]) -> None:
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))
    assert [item.canonical_test_name for item in report.results] == [
        "Hemoglobin",
        "WBC",
        "Platelets",
    ]
    assert [item.original_label for item in report.results] == [row[0] for row in rows]


@pytest.mark.parametrize("unit", ["/cumm", "cumm"])
def test_preserves_explicit_cumm_unit_spellings_for_wbc_and_platelets(unit: str) -> None:
    rows = [
        ("Haemoglobin", "13.4", "gm%", "12.0-15.5"),
        ("Total Leucocyte Count", "6.8", unit, "4,000 - 11,000"),
        ("Platelet Count", "245", unit, "150-450"),
    ]
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))
    assert report.results[0].unit == "gm%"
    assert report.results[1].unit == unit
    assert report.results[2].unit == unit
    assert report.results[1].reference_interval == "4,000 - 11,000"


def test_preserves_confirmed_lakhs_per_cumm_platelet_unit() -> None:
    rows = [
        ("Haemoglobin", "13.4", "gm%", "12.0-15.5"),
        ("Total Leukocyte Count", "6.8", "cumm", "4,000-11,000"),
        ("Platelet Count", "245", "lakhs/cumm", "1.5-4.5"),
    ]
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))
    assert report.results[2].unit == "lakhs/cumm"


def test_accepts_singular_reference_header_and_flags_around_complete_ranges() -> None:
    rows = [
        ("Haemoglobin", "10.4", "gm%", "L 12.0 - 15.5"),
        ("Total Leukocyte Count", "12.8", "/cumm", "4.0-11.0 H"),
        ("Platelet Count", "245", "/cumm", "150 to 450"),
    ]
    headings = [("Investigation", 50), ("Result", 245), ("Unit", 345), ("Reference", 430)]
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows, headings))
    first, second, third = report.results
    assert first.reference_interval == "12.0 - 15.5"
    assert first.report_flag == "L" and first.normalized_flag == "Low"
    assert second.reference_interval == "4.0-11.0"
    assert second.report_flag == "H" and second.normalized_flag == "High"
    assert third.reference_interval == "150 to 450"
    assert third.report_flag is None


def test_reference_value_header_is_one_reference_column_not_a_second_result_column() -> None:
    headings = [
        ("Investigation", 50), ("Result", 245),
        ("Unit", 345), ("Reference Value", 430),
    ]
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(CORE_ROWS, headings))
    assert [item.canonical_test_name for item in report.results] == [
        "Hemoglobin",
        "WBC",
        "Platelets",
    ]


def test_rejects_a_range_with_a_missing_bound() -> None:
    rows = [
        ("Haemoglobin", "13.4", "g/dL", "L 12.0-"),
        ("Total Leucocyte Count", "6.8", "10^9/L", "4.0-11.0"),
        ("Platelet Count", "245", "10^9/L", "150-450"),
    ]
    with pytest.raises(ReportValidationError, match="ambiguous or incomplete"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


def test_exact_label_mapping_prevents_substring_collisions() -> None:
    rows = [
        *CORE_ROWS,
        ("Mean Corpuscular Hemoglobin", "27", "pg", "26-34"),
        ("Mean Corpuscular Hemoglobin Concentration", "33", "g/dL", "31-36"),
        ("Hemoglobin Index", "1", "pg", "0-2"),
        ("Absolute Neutrophils", "2", "10^9/L", "1-7"),
    ]
    report = extract_indian_cbc_pdf_bytes(
        _coordinate_pdf(rows, columns=(50, 500, 620, 740))
    )
    names = [item.canonical_test_name for item in report.results]
    assert names.count("Hemoglobin") == 1
    assert "Mean Corpuscular Hemoglobin" in names
    assert "Mean Corpuscular Hemoglobin Concentration" in names
    assert "Hemoglobin Index" not in names
    assert "Neutrophils" not in names


@pytest.mark.parametrize("missing", ["Hemoglobin", "WBC", "Platelets"])
def test_rejects_three_or_more_rows_when_a_required_core_field_is_missing(missing: str) -> None:
    rows = [row for row in CORE_ROWS if {
        "Hemoglobin": "Hemoglobin",
        "WBC": "Total WBC Count",
        "Platelets": "Platelet Count",
    }[missing] != row[0]]
    rows.append(("Mean Corpuscular Hemoglobin", "27", "pg", "26-34"))
    with pytest.raises(ReportValidationError, match="core fields are incomplete"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


def test_rejects_missing_or_ambiguous_result_column_headers() -> None:
    rows = CORE_ROWS
    missing_result_header = [
        ("Investigation", 50), ("Unit", 345), ("Reference Range", 430),
    ]
    duplicate_result_headers = [
        ("Investigation", 50), ("Result", 220), ("Result", 290),
        ("Unit", 380), ("Reference Range", 465),
    ]
    for headings in (missing_result_header, duplicate_result_headers):
        with pytest.raises(ReportValidationError, match="recognizable CBC table header"):
            extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows, headings))


UNFLAGGED_ROWS = [
    ("Hemoglobin", "13.4", "g/dL", "12.0-15.5"),
    ("Total WBC Count", "6.8", "10^9/L", "4.0-11.0"),
    ("Platelet Count", "245", "10^9/L", "150-450"),
]


def test_missing_report_flag_stays_missing() -> None:
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(UNFLAGGED_ROWS))
    assert [(item.report_flag, item.normalized_flag) for item in report.results] == [(None, None)] * 3


def test_interpretation_does_not_treat_a_missing_flag_as_normal() -> None:
    result = interpret_cbc(extract_indian_cbc_pdf_bytes(_coordinate_pdf(UNFLAGGED_ROWS)))
    assert "not provided" in result.overall_assessment
    assert "not treated as normal" in result.overall_assessment
    assert "No supported result" not in result.overall_assessment
    assert any("not provided" in item for item in result.limitations_and_uncertainty)
    assert result.important_findings == []


@pytest.mark.parametrize("unit", ["fl", "%", "pg", "mg/dl"])
def test_rejects_a_unit_not_allowed_for_hemoglobin_in_coordinate_layout(unit: str) -> None:
    rows = [("Hemoglobin", "13.4", unit, "12.0-15.5"), *UNFLAGGED_ROWS[1:]]
    with pytest.raises(ReportValidationError, match="ambiguous or incomplete|core fields are incomplete"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


def test_rejects_a_unit_not_allowed_for_hemoglobin_in_delimited_layout() -> None:
    document = fitz.open(); page = document.new_page()
    lines = ["Example Diagnostic Laboratory", "Hb | 13.4 | fl | 12.0-15.5 | Normal", "TLC | 6.8 | 10^9/L | 4.0-11.0 | Normal", "PLT | 245 | 10^9/L | 150-450 | Normal", "MCV | 88 | fl | 80-100 | Normal"]
    for index, line in enumerate(lines): page.insert_text((72, 72 + index * 18), line, fontsize=11)
    data = document.tobytes(); document.close()
    with pytest.raises(ReportValidationError, match="core fields are incomplete"):
        extract_indian_cbc_pdf_bytes(data)


def test_rejects_a_platelet_unit_that_belongs_to_another_test() -> None:
    rows = [*UNFLAGGED_ROWS[:2], ("Platelet Count", "245", "g/dL", "150-450")]
    with pytest.raises(ReportValidationError, match="ambiguous or incomplete|core fields are incomplete"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


def test_report_carries_no_hardcoded_confidence_scores() -> None:
    report = extract_indian_cbc_pdf_bytes(_pdf_bytes())
    dumped = report.model_dump()
    assert "classification_confidence" not in dumped
    assert all("extraction_confidence" not in item for item in dumped["results"])


def test_demo_ui_does_not_display_a_confidence_score() -> None:
    from pathlib import Path

    app_js = (Path(__file__).parents[1] / "src" / "mark1" / "static" / "app.js").read_text(encoding="utf-8")
    assert "confidence" not in app_js.casefold()


@pytest.mark.parametrize(
    "hemoglobin",
    [
        ("Hemoglobin", "13.4 H", "g/dL", "12.0-15.5"),
        ("Hemoglobin", "13.4 L", "g/dL", "12.0-15.5"),
        ("Hemoglobin", "10.0 H", "g/dL", "12.0-15.5"),
        ("Hemoglobin", "16.0 Normal", "g/dL", "12.0-15.5"),
        ("Hemoglobin", "13.4", "g/dL", "12.0 - 15.5 H"),
    ],
)
def test_coordinate_layout_rejects_a_flag_that_contradicts_the_reports_range(hemoglobin: tuple[str, str, str, str]) -> None:
    rows = [hemoglobin, *UNFLAGGED_ROWS[1:]]
    with pytest.raises(ReportValidationError, match="Hemoglobin.*inconsistent with the report's reference interval"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


def test_delimited_layout_rejects_a_normal_flag_outside_the_reports_range() -> None:
    document = fitz.open(); page = document.new_page()
    lines = ["Example Diagnostic Laboratory", "Hb | 13.4 | g/dL | 12.0-15.5 | Normal", "TLC | 6.8 | 10^9/L | 4.0-11.0 | Normal", "PLT | 95 | 10^9/L | 150-450 | Normal"]
    for index, line in enumerate(lines): page.insert_text((72, 72 + index * 18), line, fontsize=11)
    data = document.tobytes(); document.close()
    with pytest.raises(ReportValidationError, match="Platelets.*inconsistent with the report's reference interval"):
        extract_indian_cbc_pdf_bytes(data)


def test_thousands_separated_range_is_compared_numerically() -> None:
    rows = [
        ("Haemoglobin", "13.4", "gm%", "12.0-15.5"),
        ("Total Leukocyte Count", "12,500 H", "cumm", "4,000-11,000"),
        ("Platelet Count", "245", "10^9/L", "150-450"),
    ]
    report = extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))
    assert report.results[1].normalized_flag == "High"


def test_results_keep_printed_text_parsed_bounds_and_location() -> None:
    first = extract_indian_cbc_pdf_bytes(_coordinate_pdf(CORE_ROWS)).results[0]
    assert (first.value, first.original_value_text) == (Decimal("16.1"), "16.1")
    assert (first.reference_low, first.reference_high) == (Decimal("12.0"), Decimal("15.5"))
    assert first.page_number == 1 and first.line_number is None
    assert "Hemoglobin" in first.source_text and first.source_bbox is not None


def test_interpretation_findings_cite_the_source_page() -> None:
    result = interpret_cbc(extract_indian_cbc_pdf_bytes(_coordinate_pdf(CORE_ROWS)))
    hemoglobin = next(item for item in result.important_findings if item.test_name == "Hemoglobin")
    assert hemoglobin.page_number == 1
    assert hemoglobin.source_text and "16.1" in hemoglobin.source_text


def test_demo_ui_labels_indian_page_numbers_as_pages() -> None:
    from pathlib import Path

    app_js = (Path(__file__).parents[1] / "src" / "mark1" / "static" / "app.js").read_text(encoding="utf-8")
    assert "source_line: item.page_number" not in app_js
    assert "`Page ${" in app_js


def test_signed_value_text_is_rejected_by_the_shared_rules() -> None:
    rows = [("Hemoglobin", "+13.4", "g/dL", "12.0-15.5"), *UNFLAGGED_ROWS[1:]]
    with pytest.raises(ReportValidationError, match="does not match its printed text"):
        extract_indian_cbc_pdf_bytes(_coordinate_pdf(rows))


def _delimited_pdf(header_lines: list[str]) -> bytes:
    rows = [
        "Hb | 13.4 | g/dL | 12.0-15.5 | Normal",
        "TLC | 6.8 | 10^9/L | 4.0-11.0 | Normal",
        "PLT | 245 | 10^9/L | 150-450 | Normal",
    ]
    document = fitz.open()
    page = document.new_page()
    for index, line in enumerate(header_lines + rows):
        page.insert_text((72, 72 + index * 18), line, fontsize=11)
    data = document.tobytes()
    document.close()
    return data


@pytest.mark.parametrize(
    ("header_lines", "expected"),
    [
        (["Example Diagnostic Laboratory", "Complete Blood Count"], "Example Diagnostic Laboratory"),
        (["Complete Blood Count", "Haematology", "Example Diagnostic Laboratory"], "Example Diagnostic Laboratory"),
        (["Complete Blood Count", "Haematology", "Department", "Example Diagnostic Laboratory"], None),
        (["Laboratory Ref No 40213", "Complete Blood Count"], None),
        (["12 Synthetic Road Laboratory Lane", "Example Diagnostic Laboratory"], "Example Diagnostic Laboratory"),
    ],
)
def test_laboratory_name_comes_only_from_the_digit_free_letterhead(
    header_lines: list[str], expected: str | None
) -> None:
    assert extract_indian_cbc_pdf_bytes(_delimited_pdf(header_lines)).laboratory_name == expected
