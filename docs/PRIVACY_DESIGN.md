# Privacy Design

Mark 1 is still a synthetic-data-only development build. This document records the privacy rules the code already follows, so later work keeps them. It is not a substitute for the privacy, security and regulatory review planned for M4 (see [the roadmap](ROADMAP.md)).

## 1. In-memory processing only

- The browser reads the chosen PDF and sends it once, base64-encoded in a JSON body, to `POST /v1/cbc/pdf-analyses`. Pasted text goes to `POST /v1/synthetic/cbc/analyses`.
- The API decodes the PDF into a `bytes` object and opens it with `fitz.open(stream=...)`. Nothing is written to disk: no temporary file, no upload folder, no cache.
- The decoded PDF, the extracted text and the result exist only for the duration of the request and are released when the response is sent.
- Limits are applied before any expensive work: a request whose declared size is over the limit is refused before its body is read, `pdf_base64` has a maximum length (20 MB of PDF), and a PDF with more than 10 pages is refused right after it is opened, before any page is read.

## 2. No storage and no logging of content

- There is no database, file store or queue. The API has no endpoint that returns an earlier result.
- The code never logs a request body, a decoded PDF, extracted text or a result. The only log lines are the server's access log (method, path and status code).
- Error responses do not echo submitted content. Validation errors name the failing field and the reason, never the value sent.
- `tests/test_api_privacy.py` sends synthetic reports through every endpoint with logging at `DEBUG` and checks that no report text or PDF content appears in any log record or in error responses.
- The repository's `.gitignore` refuses PDFs, office documents, upload folders and patient-data folders. The only exception is `tests/benchmark/reports/`, which holds synthetic PDFs only.

## 3. Personal fields are never extracted

- The shared `LabReport` and `LabResult` models ([schema](LAB_REPORT_SCHEMA.md)) have no field for a name, age, sex, date of birth, ID, phone number, address or referring doctor, and they refuse unknown fields, so none can be added in passing.
- The readers take only rows that match a supported test label and the laboratory name from the report's letterhead. The laboratory name is read only from the first three lines of page 1 and only from a line with no digits, so an address, phone number, registration number or patient banner is not picked up.
- Each result keeps its `source_text` (the printed row) for traceability. That row is a test result line, not the patient banner.
- The benchmark in `tests/benchmark` prints a fake patient-details block on every synthetic report, and `tests/test_benchmark_privacy.py` checks that none of those details reach the reader's output.

## 4. Age band is asked, not read

Interpretation can depend on age, but the age printed on a report is a personal detail. Mark 1 therefore never reads age, sex or pregnancy status from the report. The demo page asks the user to pick an age band (`child`, `adult`, `older_adult`, or "prefer not to say"), and the choice is sent as `context.age_group` with the request. If no band is given, the explanation lists the age group as missing information instead of guessing it.

## What this does not yet cover

Authentication, consent, encryption in transit beyond the local development server, retention policies for any future storage, and jurisdiction-specific review are not implemented. Real patient documents must not be used until that M4 work is done.
