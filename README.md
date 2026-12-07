# Mark 1

Mark 1 is an early, safety-first laboratory-report explanation project. The current build is a development-only slice for complete blood count (CBC) reports: it extracts results from **synthetic, machine-readable** CBC text or text-based PDFs and gives a bounded, non-diagnostic explanation of the report's own flags.

It is not ready for real patient data, diagnosis, urgency assessment, or clinical use.

## Set up

Python 3.11 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

On macOS or Linux, activate with `source .venv/bin/activate`. Runtime dependencies are in `pyproject.toml` under `dependencies`; test and lint tools are in the `dev` extra.

## Run locally

```powershell
python -m uvicorn mark1.api:app --reload
```

Open `http://127.0.0.1:8000/` for the demo page, or `http://127.0.0.1:8000/docs` for the API contract. Use only synthetic reports.

## Test and lint

```powershell
python -m pytest
ruff check .
python scripts/run_benchmark.py
```

The benchmark reports reading accuracy on the synthetic Indian CBC cases in `tests/benchmark`; see [its README](tests/benchmark/README.md). GitHub Actions runs ruff, pytest and the benchmark on every push and pull request.

## API

- `GET /health` returns a development liveness signal.
- `POST /v1/synthetic/cbc/analyses` takes synthetic CBC text and an optional `context`, and returns `{report, interpretation}`.
- `POST /v1/cbc/pdf-analyses` takes one base64-encoded PDF, a `layout` (`synthetic` or `indian`) and an optional `context`, and returns `{report, interpretation}`. The PDF is sent once and both results come back together.
- `POST /v1/synthetic/cbc/extractions`, `/v1/synthetic/cbc/pdf-extractions` and `/v1/indian-cbc/pdf-extractions` return the extracted report only.

`report` is the shared `LabReport` ([schema](docs/LAB_REPORT_SCHEMA.md)). `context.age_group` is chosen by the user and is never read from the report.

PDFs are processed in memory only, limited to 20 MB and 10 pages, and must contain selectable text: scanned and image-only PDFs are refused. Unsupported or ambiguous input returns an error rather than a guess. See [the privacy design](docs/PRIVACY_DESIGN.md).

## Documentation

- [Roadmap](docs/ROADMAP.md) and [product vision](docs/PRODUCT_VISION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Synthetic CBC text format](docs/M1_CBC_EXTRACTION.md), [text-based PDFs](docs/M1_PDF_EXTRACTION.md), [Indian CBC layouts](docs/INDIAN_CBC_LAYOUT_EXTRACTION.md)
- [Shared LabReport schema](docs/LAB_REPORT_SCHEMA.md)
- [Interpretation engine](docs/M1_INTERPRETATION_ENGINE.md)
- [Privacy design](docs/PRIVACY_DESIGN.md)
