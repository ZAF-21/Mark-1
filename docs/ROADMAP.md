# Mark 1 Roadmap

## Current milestone: M0 — Product and safety foundation

**Status:** In progress. The project has repository and local-development setup, but no application implementation has started.

**Objective:** Convert the product vision into reviewed boundaries, measurable safety requirements, and an implementation-ready plan without processing real patient documents.

**Completed (reported):**

- Python, virtual environment, Git, Node.js/npm, VS Code, and relevant Python extensions installed.
- Codex CLI installed and authenticated.
- GitHub repository created and an initial commit pushed.
- An `AGENTS.md` file created in the repository (not available in the supplied workspace for this review).

**M0 deliverables:**

- Product vision documented.
- Proposed modular architecture and open technical decisions documented.
- Initial scope and explicit non-goals recorded.
- `AGENTS.md` reviewed once the actual repository is available.
- Risk register and clinical-governance owner defined.
- First supported-report specification and synthetic evaluation plan approved.

**Exit criteria:** A qualified owner approves the initial report type, source/evidence policy, privacy assumptions, escalation-policy work plan, and the next milestone's acceptance criteria.

## M1 — Narrow vertical slice with synthetic data

**Goal:** Demonstrate a safe, testable end-to-end path for one narrowly defined report subtype using only synthetic or appropriately reviewed fixtures.

**Candidate scope:** One machine-readable CBC report format, subject to approval.

**Work:**

- Establish repository layout, local developer instructions, linting/formatting, and automated tests only after approval.
- Define typed schemas for documents, extracted measurements, source locations, confidence, and explanation results.
- Build deterministic PDF text extraction for the selected synthetic format.
- Implement explicit extraction validation and user-visible uncertainty states.
- Render a non-diagnostic, template-led explanation of extracted values and report-provided ranges.
- Create fixtures and tests for valid, incomplete, malformed, and ambiguous reports.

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

Proceed to **M0 completion**, not application implementation. The immediate next step is a short design-review session to approve a single initial report subtype (recommended: a machine-readable synthetic CBC format), identify the clinical reviewer and evidence-source policy, and define the safety/evaluation acceptance criteria for M1.

Once those decisions are approved, M1 can begin with a deliberately narrow, synthetic-data-only vertical slice.



