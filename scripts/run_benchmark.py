"""Run Mark 1's Indian CBC PDF reader on every benchmark case and report accuracy.

For each case in ``tests/benchmark`` this prints:

* the report-level outcome of ``extract_indian_cbc_pdf_bytes`` (accepted, or
  rejected and why) next to the expected outcome;
* fields correct and fields wrong, over the rows the reader produced;
* rows missed (expected, never produced), rows rejected (produced, then failed
  a validation rule) and extra rows (produced, not expected);
* any patient-detail text found anywhere in the output (must be zero).

The public reader is all-or-nothing: one bad row rejects the whole report. To
see which rows go wrong, the row-level pass below repeats the reader's own row
loop and catches each row's validation error separately. It uses the reader's
private helpers and must be kept in step with ``extract_indian_cbc_pdf_bytes``.

The numbers are reported, not asserted; only the privacy check is a test
(``tests/test_benchmark_privacy.py``).

Run from the repository root: ``python scripts/run_benchmark.py [--details] [--json]``.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore", message="The `fitz` API is deprecated")

import pymupdf  # noqa: E402

from mark1.indian_cbc import extraction as reader  # noqa: E402
from mark1.pdf_extraction import PdfTextExtractionError  # noqa: E402
from mark1.schema import LabReport, LabResult  # noqa: E402
from mark1.validation import ReportValidationError  # noqa: E402

BENCHMARK_DIR = ROOT / "tests" / "benchmark"
COMPARED_FIELDS = (
    "original_label", "value", "original_value_text", "unit", "reference_interval",
    "reference_low", "reference_high", "report_flag", "normalized_flag", "page_number",
)


@dataclass
class CaseResult:
    case_id: str
    report_outcome: str
    expected_report_outcome: str
    report_error: str | None = None
    fields_total: int = 0
    fields_correct: int = 0
    fields_wrong: int = 0
    rows_expected: int = 0
    rows_found: int = 0
    rows_missed: int = 0
    rows_rejected: int = 0
    rows_rejected_as_expected: int = 0
    rows_wrongly_accepted: int = 0
    rows_extra: int = 0
    patient_detail_leaks: list[str] = field(default_factory=list)
    mismatches: list[str] = field(default_factory=list)
    row_notes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RowPass:
    """What the reader's row loop produced, with each row's failure kept separate."""

    laboratory_name: str | None
    accepted: list[LabResult]
    rejected: list[tuple[str | None, str]]  # (canonical name if known, error message)


def case_ids(benchmark_dir: Path = BENCHMARK_DIR) -> list[str]:
    return sorted(path.stem for path in (benchmark_dir / "reports").glob("*.pdf"))


def load_case(case_id: str, benchmark_dir: Path = BENCHMARK_DIR) -> tuple[bytes, LabReport, dict]:
    pdf = (benchmark_dir / "reports" / f"{case_id}.pdf").read_bytes()
    expected = LabReport.model_validate_json((benchmark_dir / "expected" / f"{case_id}.json").read_text("utf-8"))
    meta = json.loads((benchmark_dir / "meta" / f"{case_id}.json").read_text("utf-8"))
    return pdf, expected, meta


def run_report(pdf: bytes) -> tuple[LabReport | None, str | None]:
    """Call the public reader exactly as the API does."""
    try:
        return reader.extract_indian_cbc_pdf_bytes(pdf), None
    except (ReportValidationError, PdfTextExtractionError) as error:
        return None, str(error)


def run_rows(pdf: bytes) -> RowPass:
    """Mirror the row loop of ``extract_indian_cbc_pdf_bytes``, catching per-row errors."""
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        rows = reader._rows(document)
    layouts = reader._find_layouts(rows)
    accepted: list[LabResult] = []
    rejected: list[tuple[str | None, str]] = []
    for row in rows:
        layout = layouts.get(row.page_number)
        delimited = "|" in row.text
        if layouts and (layout is None or row.y <= layout.header_y):
            continue
        if not layouts and not delimited:
            continue
        try:
            result = reader._parse_delimited_row(row) if delimited else reader._parse_row(row, layout)
        except (ReportValidationError, ValueError) as error:
            if delimited:
                label = row.text.split("|", 1)[0]
            else:
                label = " ".join(word[4] for word in reader._words_by_column(row, layout).get("label", []))
            rejected.append((reader._canonical_label(label), str(error)))
            continue
        if result is not None:
            accepted.append(result)
    return RowPass(reader._laboratory_name(rows), accepted, rejected)


def find_leaks(texts: list[str], patient_details: list[str]) -> list[str]:
    """Return each patient-detail string that appears in any of ``texts``.

    Matching ignores case, and is done both with whitespace collapsed and with it
    removed, so ``+91 90000 10001`` is also caught when printed as ``+919000010001``.
    """
    joined = " ".join(texts).casefold()
    spaced = " ".join(joined.split())
    unspaced = "".join(joined.split())
    leaks = []
    for detail in patient_details:
        needle = detail.casefold()
        if " ".join(needle.split()) in spaced or "".join(needle.split()) in unspaced:
            leaks.append(detail)
    return leaks


def output_texts(report: LabReport | None, report_error: str | None, rows: RowPass) -> list[str]:
    """Everything the reader emitted for one PDF, as text, for the privacy check."""
    texts = [report.model_dump_json() if report else "", report_error or ""]
    texts.append(rows.laboratory_name or "")
    texts.extend(result.model_dump_json() for result in rows.accepted)
    texts.extend(message for _, message in rows.rejected)
    return texts


def score_case(case_id: str, benchmark_dir: Path = BENCHMARK_DIR) -> CaseResult:
    pdf, expected, meta = load_case(case_id, benchmark_dir)
    report, report_error = run_report(pdf)
    rows = run_rows(pdf)
    expected_rejections = set(meta.get("expected_rejected_rows", []))
    result = CaseResult(
        case_id=case_id,
        report_outcome="accepted" if report else "rejected",
        expected_report_outcome=meta.get("expected_report_outcome", "accepted"),
        report_error=report_error,
        rows_expected=len(expected.results),
    )

    # Report-level field: the laboratory name.
    result.fields_total += 1
    if rows.laboratory_name == expected.laboratory_name:
        result.fields_correct += 1
    else:
        result.fields_wrong += 1
        result.mismatches.append(
            f"laboratory_name: expected {expected.laboratory_name!r}, got {rows.laboratory_name!r}"
        )

    produced = list(rows.accepted)
    rejected = list(rows.rejected)
    for row in expected.results:
        name = row.canonical_test_name
        should_reject = name in expected_rejections
        if not should_reject:
            result.fields_total += len(COMPARED_FIELDS)
        match = next((item for item in produced if item.canonical_test_name == name), None)
        if match is not None:
            produced.remove(match)
            result.rows_found += 1
            if should_reject:
                result.rows_wrongly_accepted += 1
                result.row_notes.append(f"{name}: accepted, but the case expects it rejected")
                continue
            for field_name in COMPARED_FIELDS:
                want, got = getattr(row, field_name), getattr(match, field_name)
                if want == got:
                    result.fields_correct += 1
                else:
                    result.fields_wrong += 1
                    result.mismatches.append(f"{name}.{field_name}: expected {want!r}, got {got!r}")
            continue
        rejection = next((item for item in rejected if item[0] == name), None)
        if rejection is not None:
            rejected.remove(rejection)
            if should_reject:
                result.rows_rejected_as_expected += 1
                result.row_notes.append(f"{name}: rejected as expected ({rejection[1]})")
            else:
                result.rows_rejected += 1
                result.row_notes.append(f"{name}: rejected ({rejection[1]})")
            continue
        result.rows_missed += 1
        result.row_notes.append(f"{name}: missed{' (expected a rejection)' if should_reject else ''}")

    result.rows_extra = len(produced) + len(rejected)
    result.row_notes.extend(f"{item.canonical_test_name}: extra row" for item in produced)
    result.row_notes.extend(f"{name or 'unrecognised row'}: extra rejection ({message})" for name, message in rejected)
    result.patient_detail_leaks = find_leaks(output_texts(report, report_error, rows), meta["patient_details"])
    return result


def _table(results: list[CaseResult]) -> str:
    header = ("case", "report", "expected", "fields ok", "wrong", "missed", "rejected", "extra", "leaks")
    lines = [header]
    for r in results:
        rejected = f"{r.rows_rejected}" + (f" (+{r.rows_rejected_as_expected} exp.)" if r.rows_rejected_as_expected else "")
        lines.append((
            r.case_id, r.report_outcome, r.expected_report_outcome,
            f"{r.fields_correct}/{r.fields_total}", str(r.fields_wrong),
            f"{r.rows_missed}/{r.rows_expected}", rejected, str(r.rows_extra), str(len(r.patient_detail_leaks)),
        ))
    widths = [max(len(line[i]) for line in lines) for i in range(len(header))]
    return "\n".join("  ".join(cell.ljust(width) for cell, width in zip(line, widths, strict=True)) for line in lines)


def summarize(results: list[CaseResult]) -> dict:
    total = lambda key: sum(getattr(r, key) for r in results)  # noqa: E731
    fields_total = total("fields_total")
    return {
        "cases": len(results),
        "reports_accepted": sum(r.report_outcome == "accepted" for r in results),
        "reports_with_expected_outcome": sum(r.report_outcome == r.expected_report_outcome for r in results),
        "fields_total": fields_total,
        "fields_correct": total("fields_correct"),
        "fields_wrong": total("fields_wrong"),
        "field_accuracy": round(total("fields_correct") / fields_total, 4) if fields_total else None,
        "rows_expected": total("rows_expected"),
        "rows_found": total("rows_found"),
        "rows_missed": total("rows_missed"),
        "rows_rejected": total("rows_rejected"),
        "rows_rejected_as_expected": total("rows_rejected_as_expected"),
        "rows_wrongly_accepted": total("rows_wrongly_accepted"),
        "rows_extra": total("rows_extra"),
        "patient_detail_leaks": sum(len(r.patient_detail_leaks) for r in results),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report Mark 1 report-reading accuracy on the benchmark.")
    parser.add_argument("--dir", type=Path, default=BENCHMARK_DIR, help="benchmark directory")
    parser.add_argument("--details", action="store_true", help="list every mismatch and row note per case")
    parser.add_argument("--json", action="store_true", help="print machine-readable results instead of a table")
    args = parser.parse_args(argv)

    results = [score_case(case_id, args.dir) for case_id in case_ids(args.dir)]
    summary = summarize(results)
    if args.json:
        print(json.dumps({"summary": summary, "cases": [asdict(r) for r in results]}, indent=2, default=str))
        return 0

    print(_table(results))
    print()
    s = summary
    print(f"Reports accepted:          {s['reports_accepted']}/{s['cases']} "
          f"(outcome as expected: {s['reports_with_expected_outcome']}/{s['cases']})")
    print(f"Fields correct:            {s['fields_correct']}/{s['fields_total']} ({s['field_accuracy']:.1%})")
    print(f"Fields wrong:              {s['fields_wrong']}")
    print(f"Rows found:                {s['rows_found']}/{s['rows_expected']}")
    print(f"Rows missed:               {s['rows_missed']}")
    print(f"Rows rejected:             {s['rows_rejected']} (plus {s['rows_rejected_as_expected']} rejected as expected)")
    print(f"Rows wrongly accepted:     {s['rows_wrongly_accepted']}")
    print(f"Extra rows:                {s['rows_extra']}")
    print(f"Patient-detail leaks:      {s['patient_detail_leaks']} (must be 0)")
    for r in results:
        if r.patient_detail_leaks:
            print(f"  LEAK in {r.case_id}: {', '.join(repr(text) for text in r.patient_detail_leaks)}")
    if args.details:
        for r in results:
            print(f"\n== {r.case_id}: report {r.report_outcome}" + (f" ({r.report_error})" if r.report_error else ""))
            for line in r.mismatches + r.row_notes:
                print(f"   {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
