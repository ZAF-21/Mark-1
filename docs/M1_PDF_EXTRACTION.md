# M1 Text-Based PDF Extraction

## Purpose

This increment adds extraction from a **synthetic, text-based PDF** into the existing narrow CBC parser. It proves that Mark 1 can preserve machine-readable report text before structured extraction without silently treating a scan as text.

## Supported input

- A valid PDF with selectable, machine-readable text.
- The exact synthetic CBC layout defined in [the CBC extraction contract](M1_CBC_EXTRACTION.md).

The extractor may read text across multiple pages, but the combined text must still match the documented CBC layout. A PDF may have at most 10 pages; the page count is checked right after the PDF is opened, before any page is read. Through the API, the PDF is also limited to 20 MB and is processed in memory only (see [the privacy design](PRIVACY_DESIGN.md)).

## Safe failure behavior

The extractor refuses:

- Non-PDF paths.
- Corrupt or unreadable PDFs.
- PDFs with more than 10 pages.
- PDFs with no machine-readable text, including blank and image-only/scanned PDFs.
- Text-based PDFs that do not match the approved synthetic CBC format.

No OCR fallback is used. A caller must present these failures as unsupported input or extraction uncertainty; it must not show an interpretation.

## Deliberate limitations

- No JPG or PNG input.
- No OCR, handwriting recognition, or photograph support.
- No patient-document uploads or storage.
- No clinical interpretation, diagnosis, urgency assessment, or treatment guidance.

OCR will be considered only as a separately evaluated increment with confidence thresholds, confirmation behavior, and synthetic scan benchmarks.

