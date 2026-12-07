"""No patient-detail text may appear in anything the reader returns for a benchmark PDF.

Accuracy on the benchmark is reported by ``scripts/run_benchmark.py`` and is not
asserted here. This test only enforces the privacy rule, on every case.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pymupdf
import pytest

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("run_benchmark", ROOT / "scripts" / "run_benchmark.py")
run_benchmark = importlib.util.module_from_spec(_SPEC)
sys.modules["run_benchmark"] = run_benchmark
_SPEC.loader.exec_module(run_benchmark)

CASE_IDS = run_benchmark.case_ids()


def test_benchmark_has_cases() -> None:
    assert len(CASE_IDS) >= 12


@pytest.mark.parametrize("case_id", CASE_IDS)
def test_no_patient_detail_text_appears_in_reader_output(case_id: str) -> None:
    pdf, _, meta = run_benchmark.load_case(case_id)
    details = meta["patient_details"]
    assert details, f"{case_id} lists no patient details to check for"

    # The check is only meaningful if the PDF really prints those details.
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        printed = [page.get_text() for page in document]
    assert run_benchmark.find_leaks(printed, details) == details

    report, report_error = run_benchmark.run_report(pdf)
    rows = run_benchmark.run_rows(pdf)
    leaks = run_benchmark.find_leaks(run_benchmark.output_texts(report, report_error, rows), details)
    assert leaks == [], f"patient details in reader output for {case_id}: {leaks}"
