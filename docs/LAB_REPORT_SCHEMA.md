# Shared Lab Report Schema and Validation

Every report reader in Mark 1 produces the same model, `LabReport` in `src/mark1/schema.py`, and the interpreter reads that model directly. There is no adapter between readers and the interpreter, so nothing a reader extracts is dropped on the way.

## `LabResult`

| Field | Meaning |
| --- | --- |
| `canonical_test_name` | Supported test name, such as `Hemoglobin` or `WBC` |
| `original_label` | The label as printed, such as `Hb` or `Total Leucocyte Count` |
| `value`, `original_value_text` | Parsed `Decimal` and the value text as printed |
| `unit` | Unit as printed; never converted |
| `reference_interval`, `reference_low`, `reference_high` | Interval as printed and its parsed bounds |
| `report_flag`, `normalized_flag` | Flag as printed (`H`, `Low`, ...) and its normalized form (`Low`, `High`, `Normal`, `Borderline`), or `None` when the report has no flag |
| `page_number`, `line_number` | Where the row was found: a PDF page, or a line of plaintext input |
| `source_text`, `source_bbox` | The source row's text and, for layout PDFs, its bounding box |
| `extraction_method` | Which reader produced the row |

`LabReport` holds `schema_version`, `document_type`, the report's `laboratory_name` and `results`. Neither model has, or accepts, any patient identity field such as name, age, sex, ID, phone or address: unknown fields are refused.

## Validation

`src/mark1/validation.py` holds every acceptance rule, and every reader calls `validate_result` per row and `validate_report` per report. `interpret_cbc` validates its input again, so a `LabReport` from any future reader, including an LLM-based one, is held to the same rules:

- each test has an explicit allow-list of units (`SUPPORTED_UNITS`);
- the printed interval must parse to a complete ascending range that equals `reference_low`/`reference_high`;
- `value` must equal `original_value_text`, and `normalized_flag` must equal the normalized `report_flag`;
- a `Normal`, `High` or `Low` flag must agree with the report's own interval;
- Hemoglobin, WBC and Platelets must each appear exactly once.

No clinical threshold is used. Readers only decide how to find rows in their own format, such as the plaintext table's five columns or a PDF's column positions.
