# M1 Synthetic CBC Extraction Contract

## Purpose

This first vertical slice demonstrates safe, traceable extraction from one synthetic, machine-readable text format. The format can be supplied as plain text or inside a text-based PDF; the PDF path extracts the selectable text and passes it to this same parser (see [text-based PDF extraction](M1_PDF_EXTRACTION.md)). It is not an OCR implementation, medical interpretation service, diagnostic tool, or real-patient-data workflow.

## Supported input

The parser accepts exactly this shape:

```text
Laboratory name

Test | Value | Unit | Reference Interval | Flag
Hemoglobin | <numeric value> | <unit> | <report-provided interval> | <report-provided flag>
WBC | <numeric value> | <unit> | <report-provided interval> | <report-provided flag>
Platelets | <numeric value> | <unit> | <report-provided interval> | <report-provided flag>
```

A `<numeric value>` must be a plain decimal such as `13.4` or `245`: no sign, exponent, underscore or thousands separator.

The parser returns the shared `LabReport` model described in [the shared schema](LAB_REPORT_SCHEMA.md). Each result preserves its line number, source text, value, unit, report-provided reference interval, and report-provided flag, and is checked by the shared rules in `mark1.validation`. The parser does not compute or substitute clinical ranges.

## Safe failure behavior

The parser rejects empty documents, unsupported headers, malformed rows, empty fields, duplicate tests, non-numeric values, and reports missing a required M1 test. It also rejects a row whose flag contradicts that row's own reference interval: `Normal` outside the interval, `High` at or below its upper bound, or `Low` at or above its lower bound. No other threshold is used. Callers must present these failures as extraction uncertainty and must not continue to clinical interpretation.

## Deliberate limitations

- Input is synthetic plaintext, or a synthetic text-based PDF containing it. Scanned PDFs, images and OCR are not supported.
- The required M1 tests are Hemoglobin, WBC, and Platelets only.
- No result is interpreted as normal, abnormal, urgent, or diagnostic by this code; report flags are merely preserved source text.
- A qualified clinical review and evaluation plan are required before any interpretation layer is considered.

