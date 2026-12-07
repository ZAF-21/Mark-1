from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import unittest

from mark1 import ReportValidationError, extract_cbc_report


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "synthetic_cbc.txt"


class ExtractCbcReportTests(unittest.TestCase):
    def test_extracts_each_value_with_its_reported_metadata(self) -> None:
        report = extract_cbc_report(FIXTURE_PATH.read_text(encoding="utf-8"))

        self.assertEqual(report.laboratory_name, "Example Diagnostic Laboratory")
        self.assertEqual(len(report.results), 3)
        self.assertEqual(report.results[0].canonical_test_name, "Hemoglobin")
        self.assertEqual(report.results[0].value, Decimal("13.4"))
        self.assertEqual(report.results[0].unit, "g/dL")
        self.assertEqual(report.results[0].reference_interval, "12.0-15.5")
        self.assertEqual(report.results[0].report_flag, "Normal")
        self.assertEqual(report.results[0].normalized_flag, "Normal")
        self.assertEqual(report.results[0].original_value_text, "13.4")
        self.assertEqual(report.results[0].reference_low, Decimal("12.0"))
        self.assertEqual(report.results[0].reference_high, Decimal("15.5"))
        self.assertEqual(report.results[0].line_number, 4)
        self.assertEqual(report.results[0].extraction_method, "synthetic_pipe_text_v1")
        self.assertEqual(
            report.results[0].source_text,
            "Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal",
        )
        self.assertIsNone(report.results[0].page_number)

    def test_rejects_missing_required_results(self) -> None:
        report = """Example Diagnostic Laboratory

Test | Value | Unit | Reference Interval | Flag
Hemoglobin | 13.4 | g/dL | 12.0-15.5 | Normal
WBC | 6.8 | 10^9/L | 4.0-11.0 | Normal
"""

        with self.assertRaisesRegex(ReportValidationError, "Platelets"):
            extract_cbc_report(report)

    def test_rejects_malformed_rows_instead_of_guessing(self) -> None:
        report = FIXTURE_PATH.read_text(encoding="utf-8").replace(
            "WBC | 6.8 | 10^9/L | 4.0-11.0 | Normal",
            "WBC | 6.8 | 10^9/L",
        )

        with self.assertRaisesRegex(ReportValidationError, "five-column"):
            extract_cbc_report(report)

    def test_rejects_non_numeric_values_instead_of_guessing(self) -> None:
        report = FIXTURE_PATH.read_text(encoding="utf-8").replace(
            "Platelets | 245", "Platelets | two hundred forty-five"
        )

        with self.assertRaisesRegex(ReportValidationError, "non-numeric"):
            extract_cbc_report(report)


if __name__ == "__main__":
    unittest.main()
