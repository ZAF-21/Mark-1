# Report-reading accuracy benchmark

This folder measures how accurately Mark 1's Indian CBC PDF reader
(`mark1.indian_cbc.extract_indian_cbc_pdf_bytes`) reads lab reports.

```
tests/benchmark/
  reports/<case_id>.pdf      synthetic report PDF
  expected/<case_id>.json    hand-labelled LabReport: what a correct reader returns
  meta/<case_id>.json        patient details to check for leaks, expected outcome, what the case covers
  README.md
```

## Rules

1. **No real patient data, ever.** Every PDF here must be synthetic, or fully
   de-identified before it enters the repository: no real name, age, date of
   birth, phone number, address, patient or sample ID, or referring doctor, and
   no real laboratory's name, logo or address.
2. A de-identified PDF must have its identifying text replaced in the PDF
   itself (not covered by a box that leaves the text selectable underneath).
   Check with `python -c "import pymupdf; print(pymupdf.open('file.pdf')[0].get_text())"`.
3. Every case must print a fake patient-details block, and list those fake
   details in its `meta` file, so the privacy test can prove none of them
   reach the reader's output.
4. Only PDFs in `reports/` are exempted from the repository's `*.pdf` ignore
   rule. Do not put PDFs anywhere else.

## Running it

```
python scripts/run_benchmark.py            # per-case table and overall numbers
python scripts/run_benchmark.py --details  # plus every mismatch and missed row
python scripts/run_benchmark.py --json     # machine-readable
python -m pytest tests/test_benchmark_privacy.py
```

The runner reports, per case and overall: whether the report was accepted
(and whether that was the expected outcome), fields correct and wrong, rows
missed, rows rejected by validation, extra rows, and patient-detail leaks.
Fields compared per row: `original_label`, `value`, `original_value_text`,
`unit`, `reference_interval`, `reference_low`, `reference_high`,
`report_flag`, `normalized_flag` and `page_number`, plus the report's
`laboratory_name`. `source_text`, `source_bbox` and `extraction_method` are
reader-specific and not compared.

Accuracy is reported, not asserted. The only test is the privacy check:
patient-detail text must never appear in any output, including error messages.

## Adding a case

**A generated case:** add a `Case` to `CASES` in
`scripts/make_benchmark_pdfs.py` and run `python scripts/make_benchmark_pdfs.py`.
The rows you write in the `Case` are the labels: the script prints them into
the PDF and writes the same values to `expected/` and `meta/`. Output is
deterministic, so unchanged cases produce identical files. Commit all three
files for the new case.

**A de-identified real-layout PDF:** follow the rules above, then:

1. Save it as `reports/<case_id>.pdf` (lowercase, `cNN_short_description`).
2. Write `expected/<case_id>.json` by hand: a `LabReport`
   (`document_type: "indian_cbc"`, `laboratory_name` as printed, one result
   per printed row with values, units, intervals and flags exactly as printed;
   `report_flag`/`normalized_flag` are `null` when no flag is printed). It must
   load with `LabReport.model_validate_json`.
3. Write `meta/<case_id>.json`:

   ```json
   {
     "case_id": "c15_example",
     "description": "What makes this layout different.",
     "covers": ["5 columns", "flag column"],
     "synthetic": false,
     "expected_report_outcome": "accepted",
     "expected_rejected_rows": [],
     "patient_details": ["the replacement name", "the replacement phone", "..."]
   }
   ```

   Use `expected_report_outcome: "rejected"` and list the canonical test names
   in `expected_rejected_rows` when a correct reader must refuse a row, such as
   a printed flag that contradicts its own range.
