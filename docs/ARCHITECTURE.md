# Mark 1 Architecture and Decision Log

## Status

This is a proposed architecture, not an implementation specification. Each clinical, privacy, security, and model-related decision marked **Needs validation** must be reviewed before production use or real-patient processing.

## Architectural goals

- Keep the system modular enough to test and replace individual stages.
- Prefer a maintainable modular application before considering microservices.
- Keep document extraction, clinical logic, safety validation, and patient-facing generation distinct.
- Make every response auditable without exposing hidden model reasoning.
- Minimize handling and retention of sensitive information.

## Proposed logical flow

```text
Upload
  -> document classification and validation
  -> text extraction / OCR
  -> structured result extraction
  -> extraction-confidence and completeness checks
  -> patient context collection (only when necessary)
  -> bounded evidence-based interpretation
  -> safety and consistency validation
  -> patient-friendly explanation
  -> auditable response with provenance
```

An explanation must be blocked or downgraded to an uncertainty message when an earlier stage has insufficient confidence, missing essential context, or a safety-validation failure.

## Proposed module boundaries

| Module | Responsibility | Must not do |
| --- | --- | --- |
| Ingestion | Validate file type, size, malware-scanning integration point, consent state, and document classification | Interpret medical findings |
| Extraction | Obtain text from PDF or OCR; preserve source locations and confidence | Invent unreadable data |
| Structuring | Map extracted content to a typed report schema (test, value, unit, reference interval, flag, source location) | Infer an absent value or reference interval |
| Context | Collect minimal, relevant user-provided context and consent | Collect more personal data than needed |
| Interpretation | Produce bounded, source-backed clinical explanations | Diagnose or prescribe |
| Safety validation | Apply deterministic and model-assisted checks for contradictions, unsupported claims, urgency, and disclaimers | Be the sole clinical evidence source |
| Presentation | Render accessible explanations, uncertainty, questions for a clinician, and escalation messaging | Hide limitations or provenance |
| Audit/provenance | Persist versioned inputs, outputs, rules, source references, and review metadata under retention policy | Retain data indefinitely |

## Technology direction

| Area | Starting direction | Decision status |
| --- | --- | --- |
| Backend | Python, FastAPI, Pydantic | Sensible for typed APIs and document workflows; **validate** project layout and versioning strategy. |
| Frontend | React or Next.js with TypeScript | **Needs validation**: select based on the first user flow, deployment plan, and team preference. |
| Document processing | PyMuPDF for PDF text/layout; Tesseract/Pytesseract as an OCR option | **Needs validation**: benchmark on synthetic, representative reports; define confidence thresholds and fallback behavior. |
| Data store | PostgreSQL | **Needs validation**: define encrypted storage, access controls, migrations, and retention/deletion model before use with real data. |
| Vector search | pgvector only if a concrete retrieval requirement appears | Deferred; do not add pre-emptively. |
| AI orchestration | Direct, typed service pipeline first; consider LangGraph only if stateful multi-step control, retries, and audit needs justify it | Deferred decision. |
| Testing | Pytest for backend; automated frontend tests selected with frontend stack | Adopt before implementing meaningful behavior. |
| Deployment | Docker and CI/CD | Deferred until the application boundary and security model are defined. |

## Key decisions requiring validation

1. **Supported report schemas and locales.** Define which laboratory formats, units, languages, and reference-interval conventions are supported first. Do not silently generalize across labs.
2. **Critical-result policy.** Qualified clinicians must define and review the escalation taxonomy, messaging, and safe failure behavior. It must not be generated ad hoc by a model.
3. **Clinical evidence policy.** Establish approved, versioned clinical sources; citation format; update cadence; and qualified-review workflow.
4. **Model selection and boundaries.** Define the model's role, permitted inputs, structured-output requirements, temperature/controls, vendor data handling, fallback behavior, and evaluation criteria.
5. **Extraction confidence policy.** Specify when automated extraction may be shown, when user confirmation is required, and when the report must be referred for manual/clinical review.
6. **Patient context policy.** Determine the minimum context needed for each explanation and explicit rules preventing the collection of unnecessary sensitive data.
7. **Privacy and security model.** Define consent, identity/access control, encryption, logging redaction, retention duration, deletion process, regional requirements, incident response, and whether data leaves the chosen environment.
8. **Regulatory and clinical governance.** Obtain jurisdiction-specific legal and clinical advice before beta claims, real-patient processing, or clinical deployment.
9. **Audit model.** Define what is retained, for how long, and how report content, extraction, evidence versions, rules, model versions, and final output are linked without retaining unnecessary data.

## Safety design requirements

- Treat report-provided values and ranges as source data, not universal truth; preserve them with their source location.
- Separate deterministic checks from generative explanation.
- Require typed intermediate data rather than asking a model to reason from raw document text alone.
- Reject or flag claims that are not supported by extracted data and approved evidence.
- Show uncertainty and missing information prominently when they affect interpretation.
- Test critical safety checks independently; a favorable overall score cannot compensate for a missed critical case.
- Use synthetic and appropriately reviewed data in early development. Never automatically use uploads for training or benchmarking.



