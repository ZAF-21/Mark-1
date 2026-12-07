# Mark 1 Roadmap

## Status at a glance

| Milestone | Status |
| --- | --- |
| M0 — Product and safety foundation | Documentation done; the approvals in its exit criteria are not yet recorded. |
| M1 — Narrow vertical slice with synthetic data | **In progress.** Most build work is done; see below. |
| M2–M4 | Not started. |

## M0 — Product and safety foundation

**Status:** Documentation done, approvals outstanding.

**Objective:** Convert the product vision into reviewed boundaries, measurable safety requirements, and an implementation-ready plan without processing real patient documents.

**Done:**

- Local development setup, Git repository and `AGENTS.md` contributor guide.
- Product vision, proposed architecture, initial scope and non-goals documented.
- Privacy assumptions documented in [the privacy design](PRIVACY_DESIGN.md).

**Still open:**

- Risk register and a named clinical-governance owner.
- Approval of the initial report type, evidence-source policy, privacy assumptions and escalation-policy work plan.

## M1 — Narrow vertical slice with synthetic data

**Goal:** Demonstrate a safe, testable end-to-end path for one narrowly defined report subtype using only synthetic or appropriately reviewed fixtures.

**Scope:** Machine-readable CBC reports: one synthetic text format, the same format in a text-based PDF, and a small set of Indian CBC table layouts in text-based PDFs.

**Status:** In progress.

**Done:**

- Repository layout, developer instructions, `pyproject.toml`, ruff, pytest, and a GitHub Actions workflow running both.
- Shared typed `LabReport`/`LabResult` schema with source locations ([schema](LAB_REPORT_SCHEMA.md)) and one set of validation rules for every reader.
- Deterministic text extraction from text-based PDFs, in memory only, capped at 20 MB and 10 pages. Scanned PDFs are refused.
- Validation that refuses unsupported units, malformed values, and flags that contradict the report's own range, shown to the user as extraction errors.
- Non-diagnostic, template-led explanation of report flags, returned with the extraction from one request.
- Unit tests for valid, incomplete, malformed and ambiguous reports, and a 14-case synthetic benchmark with a patient-detail leak test.

**Still open:**

- Clinical review of the explanation templates and sign-off on the evidence sources.
- Raising benchmark accuracy on the layouts it currently misses (run `python scripts/run_benchmark.py`).
- Explicit confidence and user confirmation for uncertain rows; today an uncertain report is refused as a whole.

**Acceptance criteria:**

- No real patient data is used.
- Every displayed value can be traced to fixture source text.
- Tests cover extraction failure and uncertainty behavior.
- The system makes no diagnosis, treatment recommendation, or unsupported clinical claim.

## M2 — Structured interpretation and safety controls

**Goal:** Add bounded, evidence-backed explanations after clinical and evidence-policy review.

**Work:**

- Introduce approved, versioned evidence sources and provenance display.
- Add minimal context questions only where defined as necessary.
- Implement deterministic safety and consistency checks.
- Establish clinician review of explanations and a test set with normal, abnormal, ambiguous, and urgent synthetic cases.
- Measure extraction accuracy, reviewer agreement, unsupported claims, false alarms, and missed critical findings separately.

**Exit criteria:** Critical safety checks pass their independently defined thresholds; qualified reviewers sign off on the narrow supported use case.

## M3 — Broaden laboratory coverage and document types

**Goal:** Extend only after M2's safety gates are met.

**Possible increments:**

- Additional laboratory panels.
- Image-based scans of supported laboratory reports using validated OCR.
- Additional approved report layouts, units, and locales.

Each increment requires new fixtures, extraction benchmarks, clinical review, and safety evaluation; it is not automatically covered by previous results.

## M4 — Privacy, security, and controlled-beta readiness

**Goal:** Implement and independently review the safeguards required before real-patient use.

**Work:**

- Consent, authentication/authorization, encrypted storage, retention and deletion workflows.
- Logging redaction, monitoring, incident response, and access audit trails.
- Deployment hardening, threat modeling, CI/CD, backup/recovery, and operational runbooks.
- Jurisdiction-specific privacy, regulatory, and clinical-governance review.
- Controlled-beta protocol, participant communications, and escalation/support process.

**Exit criteria:** No unresolved critical clinical-safety, privacy, or security blockers; approvals and operational ownership are documented.

## Next development milestone

Finish **M1**: close the open items above, and record the M0 approvals that M1's acceptance depends on. M2 starts only after that.
