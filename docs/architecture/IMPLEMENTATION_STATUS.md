# Implementation status

What [the implementation plan](PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN.md) built, what it deliberately
did not build, and the default the code uses for each open decision. Updated with each slice.

| | |
|---|---|
| Plan | `PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN.md`, slices 0–10 |
| Baseline | [`LIVERSIRA_DOMAIN_AND_WORKFLOW_BASELINE.md`](LIVERSIRA_DOMAIN_AND_WORKFLOW_BASELINE.md) |
| AI package | `ml/` submodule, unchanged by this work (no change to LiverSira-AI was needed: the Platform uses fallbacks for N-09) |
| Last update | 12 December 2026 |

## At a glance

| Slice | Status | Where |
|---|---|---|
| 0 Baseline, ADRs, characterization tests | Done | `docs/`, `backend/tests/test_characterization.py` |
| 1 AI boundary, immutable inference records | Done | `ai/`, `inferences.py`, migration `0002` |
| 2 Research-demo data protection | Done | `storage/`, `retention.py`, export and account deletion, migration `0003` |
| 3 Roles, account status, policies, audit trail | Done | `policies/`, `identity/`, `audit.py`, `ratelimit.py`, migration `0004` |
| 4 Doctor profile and verification | Done (synthetic verification only) | `identity/doctor.py`, `routers/verification.py`, migration `0005` |
| 5 Patients, consent, CareLink | Built behind `LIVERSIRA_PHASE2_REGISTRY` (on in development and on the demo Space, off in other production deploys), test data only | `identity/patients.py`, `policies/patients.py`, `routers/care.py`, migration `0006` |
| 6 Review, decisions, patient reports | Review: on for research cases. Patient reports: behind the Phase 2 flag | `policies/review.py`, `routers/review.py`, migration `0007` |
| 7 Coordinator workflow | **Not built**: waits for D-06 | — |
| 8 Eligibility, registry, encounters, labs | Partly: the patient's record (medical history, medicines, lab results, comparisons, status summary) is built behind the Phase 2 flag (13 December 2026). Eligibility, registry and any criteria or score: **not built**, wait for D-10 | `records.py`, `routers/records.py`, migration `0008` |
| 9 Surveillance and appointments | **Not built**: waits for D-10 | — |
| 10 Notifications and production gates | Partly: runbooks, audit screens, F-21; notifications and the rest wait (Phase 3, N-04, N-07, D-11) | `docs/runbooks/` |

The server reports its gated features at `GET /api/capabilities` (`features`): `coordinator_workflow`,
`eligibility_and_registry`, `surveillance_and_appointments`, `notifications` and `risk_scores` are
always `false` in this code, so no screen can appear for them by accident.

## What each slice changed for users

- **Doctors** sign up as before and keep their private research cases. A case now needs the liver
  confirmation and the synthetic/de-identified attestation on the server, its image is stored without
  metadata, each model run is an immutable record with its provenance, and the doctor can review it
  (flags acknowledged, interpretation, next action, decisions). Doctors can apply for verification.
- **System administrators** are provisioned with `python -m liversira_api.identity.provision_admin`.
  They manage account status, decide verifications with a reason, and read the audit trail
  (metadata only, never case content). They have no case screens.
- **Patients** exist only with Phase 2 on: a verified doctor invites a synthetic patient; the
  patient claims the invitation with consent, sees their care links and consent, can withdraw
  either at once, and reads the reports their doctor published (never AI output, flags or drafts).
- **Everyone** can export their data and delete their account; sign-in is rate limited; sessions
  can be ended everywhere; every response carries a correlation ID and security headers.

## Defaults used while a decision is open

| Decision | Default in the code | Where to change it |
|---|---|---|
| D-01 patient sees AI output | Never: patient answers are an allowlist (`PatientExamination`), tested for leaks | `routers/review.py` |
| D-02 who verifies doctors | A SYSTEM_ADMIN decides; **real verification PENDING_APPROVAL** | `routers/verification.py` |
| D-03 patient self-upload | Off (not built) | — |
| D-04 patient onboarding | Doctor invitation + claim, **or** patient self-registration followed by a doctor's link request by e-mail that the patient accepts with consent | `routers/auth.py`, `routers/care.py` |
| D-05 private research cases | Kept, owner-only | `policies/cases.py` |
| D-06 coordinator | Role exists, no permissions, not registrable | `policies/__init__.py` |
| D-07 re-verification on credential change | On | `LIVERSIRA_REVERIFY_ON_CREDENTIAL_CHANGE` |
| D-08 revocation and history | Access stops at once (link or consent); records are kept; patient cases are not deleted by the demo retention nor by their doctor | `policies/patients.py`, `policies/cases.py` |
| Shared patient history (2026-12-12) | Every verified doctor the patient links to, with consent v2 (which says so), reads the patient's whole history, whoever filed each case; the read is audited (`case.view_shared`). The case stays the filing doctor's: only they review, decide, write the patient report or delete. A consent given on v1 does not share the history until the patient accepts again on v2. Pending approval with the consent text (D-04/N-05) | `policies/cases.py` (`can_view_case`), `policies/patients.py` (`shares_history`) |
| D-09 report correction | Append-only revisions; a correction needs a reason and is published again | `routers/review.py` |
| D-10 surveillance and eligibility criteria | None (not built) | — |
| D-11 AI with real patients | Off: every model is `RESEARCH_ONLY`, Phase 2 is synthetic-only | — |
| D-12 one role per account | One `primary_role` | `models.py` |
| N-01 legacy `/api/predictions` | Writes retired (410), reads kept | `LIVERSIRA_LEGACY_PREDICTIONS_ENABLED` |
| N-02 parser lesion statement | Kept, labelled with its source | `ai/adapter.py` |
| N-03 public demo | Sign-up open; retention off until the Space sets it | `LIVERSIRA_REGISTRATION_OPEN`, `LIVERSIRA_DEMO_RETENTION_DAYS` |
| N-04 storage and encryption at rest | Database storage behind `ImageStorage`; host encryption | `storage/` |
| N-05 organizations | Single tenant | — |
| N-06 legacy accounts | Active doctors, NOT_SUBMITTED | migration `0004` |
| N-07 token storage | `localStorage` + CSP (httpOnly cookie still recommended before real patients) | `frontend/src/api.ts` |
| N-08 organ gate | Automatic: the `liver` check follows the B-mode frame check (no tick); `liver_confirmed=false` still refuses; each inference records `liver_check: automatic` | `validation.py`, `routers/cases.py` |
| N-09 AI public interface | Not requested yet: the adapter uses the package as is and records the runtime per inference | `ai/adapter.py` |
| N-10 scope documents | Baseline summary committed; the full text should replace it | `docs/architecture/` |
| N-11 NLP on ultrasound reports | Kept, `RESEARCH_ONLY`, with the CT caveat | — |
| N-12 burned-in identifiers | Report text: identifiers removed by rules, English and Arabic (`deid_rules_v2`). Image metadata: stripped. Text burned into the pixels: **not checked**, recorded as `not_checked` and shown to the doctor; no OCR claims | `deidentify.py` |
| N-13 synchronous inference | Synchronous; each attempt recorded with its status | — |

## Roles, dashboard and linking (December 2026 update)

- **Sign-in by account type:** the sign-in screen has Doctor, Patient and Admin tabs; the server refuses
  an account of another type (`wrong_role`), and each type lands on its own screen (doctor dashboard,
  My care, Administration).
- **Doctor dashboard** (`GET /api/dashboard`): counts, what waits for review and the newest cases.
- **Verification** disappears once approved: the request screen redirects to Account details, which
  shows the approved licence details and a Verified mark (also in the account menu and on the
  dashboard). Updating the licence, issuer or specialty from there sends the account back to PENDING
  (D-07): patients pause until an administrator approves again. Only an administrator approves.
- **Account menu:** the name and avatar open a menu (Account details, verification while needed,
  About the model, language, sign out); the Account and About links left the main navigation.
- **Patients:** patients can sign up; a verified doctor links to them by e-mail and the patient accepts
  with consent from My care. A linked patient has a page with their examinations and a "New case for
  this patient" button.
- **New case:** nothing to tick. The organ check (from the frame type, heuristic) and the removal of
  report identifiers are automatic; the image's burned-in text is not checked and the page says so.
  "Same examination" defaults to the uploader's statement and is never verified by the system.
- **Patient features by environment:** on in development, off in production unless
  `LIVERSIRA_PHASE2_REGISTRY=true`.

## The Phase 2 features (test data only)

1. They are on in development and off in production. A demo deployment sets `LIVERSIRA_PHASE2_REGISTRY=true` (on the Space: Settings, Variables). Nothing else changes for research cases.
2. Provision an admin, have a doctor fill in their profile and ask for verification, approve it.
3. The doctor opens **Patients**, adds a synthetic patient (the tick is required) and gives the
   one-time invitation link to the test patient, who creates their account with consent.
4. The doctor can then file a new case under the patient, review it, write the patient report and
   publish it; the patient reads it under **My care**.

Using any of this with real patients, real doctors' credentials or identifiable data is
**PENDING_APPROVAL** (D-01, D-02, D-04, D-08, D-11) and must not be done on the public demo.

## What the not-built slices will need

- **Slice 7, coordinator (D-06):** a scoped assignment table (coordinator ↔ doctor or patient),
  status-only schemas with no clinical field, and tests that a coordinator cannot review, decide,
  interpret or publish. The `COORDINATOR` role constant and the policy matrix rows already deny all.
- **Slice 8, eligibility and registry (D-10):** `eligibility_reviews` (criteria version, rationale,
  reviewer), `registry_enrollments`, `encounters`, `lab_observations` (units, measured_at, nulls kept).
  Criteria are configuration with **no default values** until physicians approve them. GES or any
  risk score answers `estimate_not_available` until the population criteria are recorded as met.
- **Slice 9, surveillance (D-10):** physician-approved protocol configuration only (no prediction);
  cycle and appointment state machines; OVERDUE is a workflow state, never an escalation.
- **Slice 10, the rest:** notifications (consent-checked, never diagnosis content), object storage
  with short-lived signed URLs (N-04), httpOnly cookie sessions (N-07), monitoring and a security
  assessment, and external validation evidence before any non-research AI use (D-11).

## Known gaps and follow-ups

- **F-23** e-mail uniqueness is case-insensitive in code only. A unique index on `lower(email)`
  needs a check of the live data first (duplicates would make the migration fail).
- **F-13** the Space's torch/torchvision differ from the AI package's tested versions; each inference
  records its runtime so the drift is visible. Pinning needs the AI owner (N-09).
- **F-15/F-16** modality checks remain heuristic and NLP numbers are from CT reports: unchanged,
  shown as caveats.
- Deleting a doctor's account deletes their cases, patient cases included. Before real patients,
  patient cases must outlive the doctor's account (D-08 retention policy).
- The full baseline text should replace the committed summary (N-10).
