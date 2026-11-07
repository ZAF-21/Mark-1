# Mark 1

Mark 1 is an early, safety-first laboratory-report interpretation project. The current build is a development-only proof of a narrow capability: extraction from one **synthetic, machine-readable CBC text format**.

It is not ready for real patient data, medical interpretation, diagnosis, urgency assessment, or clinical use.

## Run locally

From PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn mark1.api:app --app-dir src --reload
```

Open `http://127.0.0.1:8000/docs` to inspect the local API contract. Use only the synthetic format described in [the M1 extraction contract](docs/M1_CBC_EXTRACTION.md).

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## API boundary

- `GET /health` returns a development liveness signal.
- `POST /v1/synthetic/cbc/extractions` extracts supported synthetic CBC text into typed fields.

For unsupported or incomplete input, the endpoint returns a validation error rather than guessing. It does not interpret values or their report flags.

