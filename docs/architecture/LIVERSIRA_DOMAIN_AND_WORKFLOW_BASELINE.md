# LiverSira — Domain Model, Permissions & Clinical Workflow Baseline (repository copy)

| | |
|---|---|
| Reference | LSA-ARCH-BASELINE-001 v1.0, 12 December 2026 |
| Status | Reference summary committed by Slice 0 of `PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN.md` |
| Change control | Baseline §10: amendments are proposed here as pull requests and approved by the product owner |

The full baseline text was supplied in the project chat and is **not** reproduced word for word here
(it was not available to the session that committed this file). This page records the parts of the
baseline that the code now depends on, so the repository is the source of truth for what was built.
The product owner should replace this summary with the full approved text when convenient (audit
decision N-10).

## Amendment proposal A-1 (from audit RC-3)

Baseline §9 note 5 says "GitHub returned 404 for the supplied URL". The Platform repository exists
and is private, which explains a 404 for an unauthenticated request. Proposed wording: "The Platform
repository is private; it was read with authenticated access for the implementation audit."

## Stages and gates (baseline §1)

- **MVP-1** — doctor-facing research prototype with synthetic or de-identified data only. Every rule
  marked MVP-1 applies to the system that is live today.
- **Phase 2** — real patients, verified doctors, CareLink, consent, eligibility, registry, surveillance.
  Everything here is `PENDING_APPROVAL` for real use and is built behind default-off feature flags,
  testable with synthetic data only (baseline §1.4).
- **Phase 3** — notifications, risk scores, follow-up prediction: `NOT_AVAILABLE` until the scientific
  gate passes.

## Roles (baseline §1.3, §2.3)

One primary role per account (D-12): `DOCTOR`, `COORDINATOR`, `PATIENT`, `SYSTEM_ADMIN`.
`SYSTEM_ADMIN` is never publicly registrable; it is provisioned out of band. Role and account status
are read from the database on every request, never from token claims alone (§2.5, §3.3.8).

## Entities (baseline §2.2) and where they live in the code

| Entity | Table | Slice |
|---|---|---|
| User | `users` (+ `primary_role`, `account_status`, `token_version`) | 3 |
| DoctorProfile / DoctorVerification | `doctor_profiles`, `doctor_verifications` | 4 |
| PatientProfile / ConsentRecord / CareLink | `patient_profiles`, `consent_records`, `care_links` | 5 |
| Case (aggregate root) | `cases` | existing, extended in 1, 2, 6 |
| ImageAsset | `image_assets` | 2 |
| AIInference / ModelVersion | `ai_inferences`, `model_versions` | 1 |
| ClinicalReview / ClinicalDecision | `clinical_reviews`, `clinical_decisions` | 6 |
| PatientReport / ReportRevision | `patient_reports`, `report_revisions` | 6 |
| AuditEvent | `audit_events` | 3 |
| Coordinator, Eligibility, Registry, Encounter, Labs, Surveillance, Appointments, Notifications | not built | 7–10, `PENDING_APPROVAL` |

## Non-negotiable rules the code enforces

1. AI inference records are immutable; a re-run is a new attempt (§2.1.4, §4.4).
2. Every inference is traceable to exact model artifacts (constitution §5 "Model Versioning").
3. NLP `not_ready` fields are never filled; review flags and evidence are preserved; disagreements are
   flagged, never reconciled silently (§5.3).
4. Grad-CAM is not shown (§5.2). No model score is shown in the web app.
5. Patients never see raw AI output; patient serializers are explicit allowlists (§2.5, §3.3.7, D-01).
6. Access to anything about a patient needs a verified doctor, an active CareLink and consent; a
   revoked link denies immediately (§4.2, §4.7, D-08).
7. Non-disclosing 404 for resources the actor may not see (§3.3.4).
8. Deny by default: every action goes through a policy function (§3.3.1–3.3.5).

## Decisions (baseline D-01 … D-12)

Wording and status are kept in the decision register of
[`PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN.md` §12](PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN.md#12-open-decision-register),
which also adds N-01 … N-13. The defaults the code uses while a decision is open are listed in
[`IMPLEMENTATION_STATUS.md`](IMPLEMENTATION_STATUS.md).
