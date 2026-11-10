# Mark 1

Mark 1 is an early, safety-first laboratory-report interpretation project. The current build is a development-only proof of a narrow capability: extraction from one **synthetic, machine-readable CBC text format**, either supplied directly as text or contained in a text-based PDF.

It is not ready for real patient data, medical interpretation, diagnosis, urgency assessment, or clinical use.

## Run locally

From PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn mark1.api:app --app-dir src --reload
```

Open `http://127.0.0.1:8000/docs` to inspect the local API contract. Use only the synthetic format described in [the M1 extraction contract](docs/M1_CBC_EXTRACTION.md).

For the presentable local demo, open `http://127.0.0.1:8000/`. It accepts synthetic CBC text or a synthetic text-based PDF and displays structured extraction only.

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## API boundary

- `GET /health` returns a development liveness signal.
- `POST /v1/synthetic/cbc/extractions` and `/pdf-extractions` extract supported synthetic CBC text or text-based PDFs into typed fields.
- `POST /v1/synthetic/cbc/interpretations` and `/pdf-interpretations` use the same bounded interpretation service after validation.

PDF requests are base64-encoded, are processed in memory only, and are limited to 20 MB of decoded PDF content. Scanned and image-only PDFs remain unsupported.

For unsupported or incomplete input, the endpoint returns a validation error rather than guessing. It does not interpret values or their report flags.

## PDF extraction library

`mark1.extract_cbc_report_from_pdf(path)` accepts a local, synthetic, text-based PDF and passes its selectable text through the same strict CBC parser. It rejects image-only and scanned PDFs; OCR is not implemented. See [the PDF extraction contract](docs/M1_PDF_EXTRACTION.md).

