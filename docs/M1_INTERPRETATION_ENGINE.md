# M1 CBC Interpretation Engine

The first explanation layer accepts only the supported synthetic CBC structure after strict extraction. It returns overall assessment, findings, possible explanations, missing information, follow-up, next steps, urgency status, limitations, and evidence sources.

## Safety boundary

- Report-provided flags are preserved; no universal reference range or severity threshold is inferred.
- It never diagnoses, prescribes, or presents a possible explanation as a conclusion.
- Urgency is always `not_determined` until qualified clinicians approve a critical-value and symptom-triage policy.
- It is synthetic-data-only and must not be used to make a medical decision.

## Current public-source registry

- [Complete Blood Count (CBC) — MedlinePlus](https://medlineplus.gov/lab-tests/complete-blood-count-cbc/)
- [Anemia — MedlinePlus](https://medlineplus.gov/ency/article/000560.htm)
- [Anemia Diagnosis — NHLBI, NIH](https://www.nhlbi.nih.gov/health/anemia/diagnosis)

The next clinical-review gate must approve every rule, its evidence version, context questions, critical-value policy, and evaluation thresholds before this expands beyond synthetic development.
