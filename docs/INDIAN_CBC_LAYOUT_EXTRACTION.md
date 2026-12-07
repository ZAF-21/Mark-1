# Indian CBC PDF Layout Extraction

The Indian CBC PDF path supports coordinate-based table association for machine-readable PDFs with recognizable investigation, result, and reference-range headings. It groups words by vertical position, preserves each word's coordinates, detects header column centers, and assigns row words to the nearest detected column. A report flag may share the result column when the PDF places `H`, `L`, `High`, `Low`, `Normal`, or `Borderline` beside the numeric result.

The earlier explicit pipe-delimited synthetic format remains supported. Both formats return the shared `LabReport` model ([shared schema](LAB_REPORT_SCHEMA.md)), preserving the original label, value text, unit, laboratory range, report flag, page number, source text, and bounding box. Every row is checked by the shared rules in `mark1.validation`.

Rows with multiple numeric result candidates, missing units or ranges, unsupported units, malformed values, or ambiguous labels are rejected. Units are checked against an explicit allow-list per canonical test (`SUPPORTED_UNITS` in `mark1/validation.py`), so a unit that is valid for one test, such as `fl` for MCV, is rejected for another, such as Hemoglobin. The report must contain Hemoglobin, WBC, and Platelets. No units are converted, ranges are not replaced, and absent flags are not inferred. When a row has a `Normal`, `High` or `Low` flag, it must agree with that row's own reference range, or extraction fails with a `ReportValidationError`; absent and `Borderline` flags are not checked.

The laboratory name is taken only from the first three lines of page 1, from the first such line that contains "laboratory" and no digits. Anything else (an address, a reference number, a "Collected at" banner further down) leaves `laboratory_name` empty. PDFs over 10 pages are refused before any page is read.

This remains a narrow synthetic development parser. It does not support arbitrary laboratory reports, scanned PDFs, OCR, or clinical validation.
