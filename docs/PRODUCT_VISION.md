# Mark 1 Product Vision

## Purpose

Mark 1 is a patient-facing application that helps people understand laboratory reports in clear, calm, and responsible language. It is designed to reduce confusion and unhelpful internet searching while making the limits of automated interpretation explicit.

Mark 1 supports understanding; it does not replace a qualified clinician, establish a diagnosis, or provide emergency care.

## Initial users and problem

People who receive laboratory results may see unfamiliar abbreviations, reference intervals, flags, and out-of-range values without enough context to know what they mean or what to do next. A useful tool must explain these findings without treating a single result as a diagnosis or creating false reassurance.

The initial user is an adult who has a laboratory report and wants a plain-language explanation before, during, or after speaking with a clinician. Support for carers and clinicians may be considered later, subject to privacy, workflow, and clinical-review requirements.

## Initial scope

The first product increment is limited to uploaded laboratory reports in PDF, JPG, and PNG formats. It should prioritize these report categories:

- Complete Blood Count (CBC)
- Liver Function Tests (LFT)
- Kidney Function Tests (KFT)
- Thyroid function
- Lipid profile
- Blood glucose and HbA1c
- Vitamins and minerals
- Urinalysis

Radiology interpretation, general medical-image analysis, and wound, injury, or trauma analysis are explicitly out of scope for the initial product.

## Product principles

1. Accuracy over coverage. Unsupported or uncertain conclusions must not be presented as facts.
2. Clinical responsibility over impressive responses. The system should avoid diagnosis and state when clinician review is needed.
3. Clarity over complexity. Explain results in accessible language while preserving meaningful nuance.
4. Evidence and provenance. Distinguish extracted report content, general clinical explanation, and system inference; retain traceable sources for clinical content.
5. Transparency about uncertainty. State missing data, unreadable values, ambiguous units, and limitations plainly.
6. Privacy by design. Treat reports as sensitive health information; obtain consent, minimize collection, and support retention and deletion controls before real patient use.
7. Safety first. Urgent or potentially critical results require conservative, prominent escalation guidance. The product must not downplay them.

## What a safe explanation should contain

For each confidently extracted result, Mark 1 should aim to present:

- The test name, measured value, unit, and report-provided reference interval.
- Whether the report flags it, without assuming a flag alone determines clinical significance.
- A concise explanation of what the test commonly reflects.
- Relevant context that may affect interpretation, including the limits of knowing only one value.
- Questions the person may consider discussing with a clinician.
- Clear escalation guidance when supported by validated safety rules.

The application should avoid inventing ranges, units, missing values, clinical histories, or diagnoses. If a document is incomplete or extraction confidence is inadequate, it should say so and ask for a clearer report or recommend professional review.

## Non-goals for the first release

- Diagnosing conditions from uploaded reports.
- Recommending medication changes, treatment plans, or self-management as personalized medical advice.
- Interpreting radiology images or non-laboratory medical images.
- Training models on user uploads by default.
- Claiming clinical correctness without qualified clinical review and validation.

## Success criteria for a controlled beta

The product is ready to consider a controlled beta only after it demonstrates, on reviewed synthetic and appropriately governed evaluation cases:

- Reliable extraction and clear presentation of supported laboratory fields.
- High agreement with qualified reviewers for bounded explanatory content.
- No unresolved critical safety failures, especially missed escalation cases.
- Low unsupported-claim and false-alarm rates acceptable to clinical reviewers.
- Clear user communication about uncertainty and the product's limitations.
- Implemented consent, access-control, retention, and deletion safeguards suitable for the planned environment.



