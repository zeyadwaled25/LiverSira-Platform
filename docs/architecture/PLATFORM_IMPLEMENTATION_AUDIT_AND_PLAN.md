# LiverSira-Platform — Implementation Audit and Staged Plan

| | |
|---|---|
| Document | PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN |
| Date | 12 December 2026 |
| Mode | Read-only discovery and planning. **No source code was changed.** |
| Platform repository | `zeyadwaled25/LiverSira-Platform` (private), branch `main`, commit `4114e6dcfe36359db5dea67a45b3b5f06f720947` (11 Dec 2026, "Tune the blur and frame checks…", PR #11) |
| AI repository | `zeyadwaled25/LiverSira-AI` (public), commit `dc075d989f7586c6bad2272bf5f69f91b8dbc9eb` — this is both the Platform's `ml/` submodule pin and the AI repo's current `main` HEAD |
| Product/domain reference | LSA-ARCH-BASELINE-001 v1.0 ("Domain Model, Permissions & Clinical Workflow Baseline", 12 Dec 2026) and the "LiverSira Project Constitution & Agent Engineering Rules", both supplied by the user in the project chat on 12 Dec 2026 |

Notation used throughout:

- **FACT** — read directly in code or docs, with `path:line` evidence.
- **RECOMMENDATION** — this audit's proposal; not approved.
- **DECISION NEEDED** — cannot be derived from sources; listed in §12.
- Mapping status: `MATCH`, `PARTIAL`, `MISSING`, `CONFLICT`, `NOT_APPLICABLE`, `UNKNOWN`.
- Gate labels from the constitution: `RESEARCH_ONLY`, `PENDING_APPROVAL`, `NOT_AVAILABLE`.

---

## 0. Source reconciliation (read first)

| # | Point | Finding | Effect on this audit |
|---|---|---|---|
| RC-1 | `docs/architecture/LIVERSIRA_DOMAIN_AND_WORKFLOW_BASELINE.md` | **Not in the repository** (FACT: `docs/` holds only `image-checks-calibration.md`). | The baseline text supplied in the project chat (LSA-ARCH-BASELINE-001 v1.0) was used as the reference. Slice 0 proposes committing it at that path. |
| RC-2 | "Approved Project Scope and Product Requirements" documents | **Not in the repository.** The only in-repo product docs are `README.md`, `API.md`, `DEPLOY.md`. | Scope facts are taken from the baseline's §1 and §9 summaries of those documents. Where this audit needed a scope fact the baseline does not restate, it is marked `UNKNOWN`. |
| RC-3 | Baseline §9 note 5: "GitHub returned 404 for the supplied URL" | **Out of date.** The repository exists and was read for this audit. It is **private**, which explains a 404 for an unauthenticated request. | The baseline is now verified against code in this document; its note 5 should be amended (change control, baseline §10). |
| RC-4 | Earlier design proposal in this project (doctor/patient flows, hospital-as-tenant for Egyptian liver centres) | Not in the repository. Per the user's instruction, the baseline supersedes it where they differ. | The tenant/organization concept is **not** in the baseline; recorded as decision N-05. |
| RC-5 | AI repository docs | Reached: `README.md`, `docs/cv/model_card.md`, `docs/nlp/phase9_pipeline.md`, `src/liversira_ai/nlp/schemas/pipeline_schema.py`, `src/liversira_ai/cv/inference.py`, `src/liversira_ai/nlp/pipeline.py`. | AI-contract comparisons in §6 are evidence-based, not `UNKNOWN`. |

---

## 1. Executive summary

**What the Platform is today (FACT).** A working, well-tested **MVP-1 research prototype**: a FastAPI modular-ish monolith plus a React/Vite/TypeScript SPA, deployed as one container (Docker, or a Hugging Face Gradio-SDK Space with a Neon PostgreSQL database). A single kind of user signs up with e-mail and password, uploads one B-mode image (and optionally a report) as a **Case**, the backend runs pre-analysis image checks, calls the frozen LiverSira-AI models through the `ml/` submodule, builds a Case review document, and stores the case (image bytes included) in the user's private history. The UI is bilingual (EN/AR with RTL), shows no model scores, no Grad-CAM, carries research disclaimers everywhere, and the About page restates the model card's limitations accurately.

**How it relates to the target (FACT + assessment).** The Platform implements the **doctor-facing Case Review** half of MVP-1 well. It implements **none** of the Phase 2/3 domain: there are no roles, no doctor verification, no patients, no consent, no CareLink, no eligibility, no encounters, no surveillance, no appointments, no audit trail, and no patient-facing projection. That is consistent with the staged delivery rules — those features are approval-gated — but it means the domain model has to grow from three tables (`users`, `cases`, `predictions`).

**What is good and must be preserved (FACT).**
- Per-user ownership checks with non-disclosing 404s on every case/prediction read and delete, with cross-user tests (`routers/cases.py:117-121`, `routers/predictions.py:148-152`, `tests/test_cases.py:250-276`, `tests/test_api.py:246-262`).
- The AI package is consumed from a pinned submodule; checkpoint and NLP freeze hashes are verified by the AI package at load (`cv/inference.py:61-76`, `nlp/pipeline.py:305-311`); missing models fail closed with 503 and never fabricate results (`services.py:42-62`, `routers/cases.py:65-69`).
- NLP `not_ready` fields are never populated; review flags are preserved and surfaced; presence/count disagreements are flagged, not reconciled (`cases.py:26-36,102-118`).
- Safe, transactional, locked Alembic migrations with a baseline-adoption path and up/down tests on PostgreSQL in CI (`migrate.py`, `tests/test_deploy.py`, `.github/workflows/ci.yml:9-38`).

**Highest-priority gaps.** See §5 for the full list. The five that matter most now:

1. **No immutable, traceable AI inference record** (F-01, F-02). The CV result stores only a model *name*; checksums, preprocessing version, calibration file hash and an inference ID are not recorded, and the NLP record's provenance is inaccurate (it says the liver-text filter did not run when the Platform ran it). This is a non-negotiable MVP-1 rule (constitution §5 "Model Versioning"), so it comes first.
2. **Uploaded clinical images and report text are stored indefinitely on a public demo with open registration**, with no retention limit and no image-metadata stripping; the MVP rule "no permanent storage of identifiable real-patient data" relies on a one-line UI hint (F-04).
3. **A legacy endpoint path (`/api/predictions/*`) bypasses the image checks**, accepts BMP, stores a free-text `patient_label`, and returns raw scores; the web app no longer uses it (F-03).
4. **A Platform-side presence reading from parser v1.2** ("The report states there is no lesion") is displayed although Phase 8/9 routed presence to P1 only — a scientific-governance conflict that needs the AI owner's decision (F-05).
5. **No identity model beyond "a user"** — no role, account status, doctor verification or policy layer (F-06, F-09, F-10). It is acceptable only while the system is strictly research/demo, and it is the foundation every Phase 2 slice depends on.

**No CRITICAL finding** (unauthorized cross-user access, privilege escalation, or destructive data risk) was found by static inspection. Tests were **not run** (see §11.1).

**First recommended slice:** Slice 1 — *AI integration boundary and immutable inference provenance* (§9), preceded by Slice 0 (documentation and characterization tests, no behaviour change).

---

## 2. Repository snapshot and architecture map

### 2.1 Inventory (FACT)

| Item | Evidence |
|---|---|
| Branch / commit | `main` @ `4114e6d` (12 commits, PRs #1–#11, 10–11 Dec 2026) |
| Backend runtime | Python ≥ 3.12 (`backend/pyproject.toml:9`), FastAPI 0.167.0, Uvicorn 0.56.0, SQLAlchemy 2.1.10, Alembic 1.20.1, PyJWT 2.15.1, bcrypt 5.1.0, Pillow 13.0.0, NumPy 2.5.4, psycopg 3.3.10 (`backend/pyproject.toml:12-33`) |
| AI dependency | `-e ../ml` (`backend/requirements.txt:3`): LiverSira-AI with torch 2.15.0, torchvision 0.29.2, transformers 5.22.2, scikit-learn 1.9.1, pydantic 2.14.2 (`ml/pyproject.toml:9-20`) |
| Frontend | React 19.3, react-router-dom 7.18, Vite 8.4, TypeScript 6.0, Vitest 5.1, Testing Library (`frontend/package.json`) |
| Backend entry point | `backend/src/liversira_api/main.py:29` `create_app()`; `uvicorn liversira_api.main:app` (lazy `__getattr__`, `main.py:88-95`) |
| Frontend entry point | `frontend/src/main.tsx` → `App.tsx` (routes), `vite.config.ts` (dev proxy `/api` → `:8000`) |
| Database | SQLite (dev default) or PostgreSQL (`db.py:14-31`, `config.py:23`); Neon in the demo (`DEPLOY.md`) |
| Migrations | Alembic, one revision `0001` (`backend/migrations/versions/0001_initial_tables.py`); safe runner `liversira_api.migrate` (`migrate.py:85-104`); production refuses an un-migrated DB (`main.py:34-41`, `migrate.py:107-118`) |
| AuthN | bcrypt password hashes (`security.py:12-20`); HS256 JWT with `sub`, `iat`, `exp` only (`security.py:23-36`); bearer token via `OAuth2PasswordBearer` (`deps.py:15,35-44`); token kept in `localStorage` (`frontend/src/api.ts:198-202`) |
| AuthZ | Per-router ownership helpers `_own()` (`routers/cases.py:117-121`, `routers/predictions.py:148-152`) and `Case.user_id == user.id` filters in list queries. No roles, no policy module. |
| File/image storage | Image bytes in the `cases.image_data` `LargeBinary` column, deferred load (`models.py:66`); served by an authenticated endpoint with `Cache-Control: private, no-store` (`routers/cases.py:129-134`). No object storage, no signed URLs. |
| AI integration | In-process import of `liversira_ai` from the submodule, lazy thread-safe load (`services.py:42-84`), adapter functions `image_response` / `report_response` (`services.py:87-147`), `Models` protocol for test fakes (`services.py:36-39`). |
| Tests | Backend: `tests/test_api.py` (auth, predictions, errors), `tests/test_cases.py` (design cases C1–C6, image checks, privacy), `tests/test_deploy.py` (migrations on SQLite and PostgreSQL, static serving), `tests/test_space.py` (deployment bundle). Frontend: 3 Vitest files, 17 test blocks (`AuthPage.test.tsx`, `NewCasePage.test.tsx`, `components/case.test.tsx`). Tests use fake models; they import `liversira_ai` modules (`tests/test_api.py:19`, `tests/test_cases.py:20-22`). |
| Configuration / secrets | `LIVERSIRA_*` env vars (`config.py:41-65`, `API.md:25-41`); production requires a ≥ 32-char JWT secret (`config.py:45-51`); `.env` gitignored; `.env.example` has no secrets. |
| CI | `.github/workflows/ci.yml`: ruff (only `E9`, `F` rules, `pyproject.toml:45-46`) + pytest with a PostgreSQL service; frontend build + vitest; Docker build + `deploy/smoke_test.py`; Space dependency-resolution dry run. |
| Deployment | `Dockerfile` (multi-stage, non-root user, `LIVERSIRA_ENV=production`), `docker-compose.yml` (app + Postgres), `deploy/huggingface/*` (public Gradio-SDK Space + private bundle repo), `.github/workflows/deploy.yml` (on CI success on `main`). |
| Operational docs | `README.md`, `API.md`, `DEPLOY.md`, `docs/image-checks-calibration.md`. No runbook for backup/restore or incident response. |

### 2.2 Architecture map (as built)

```
Browser (React SPA, EN/AR)                          LiverSira-AI (ml/ submodule @ dc075d9)
  App.tsx routes: /login /signup / /cases/:id         liversira_ai.cv.inference.Predictor  (3×ResNet-18, T, threshold)
  /history /about  (RequireAuth = UX only)            liversira_ai.nlp.pipeline.Pipeline   (P1 + hybrid H, freeze check)
  api.ts  ──Bearer JWT (localStorage)──┐              liversira_ai.nlp.liver_text          (frozen liver-text filter)
                                       ▼              liversira_ai.nlp.baseline (parser v1.2, used by F-05)
FastAPI app (main.py)                                         ▲
  routers/auth.py         users                               │ in-process import
  routers/cases.py  ──► validation.py (image checks)          │
                    ──► services.ModelService ────────────────┘
                    ──► cases.build_case (Case review JSON)
  routers/predictions.py  (legacy single-model path, unused by the SPA)
  deps.current_user (JWT → users row)
  db.py / models.py  ──► SQLite | PostgreSQL (Neon)   tables: users, cases (+image bytes), predictions
  main.serve_web_app (SPA from the same origin)
```

There is no service layer between routers and the ORM; routers build rows directly. Domain logic that exists is in `cases.py` (pure function) and `validation.py` (pure function), which is a good base for a modular monolith.

---

## 3. Existing workflows and endpoint inventory

### 3.1 Endpoint inventory (FACT)

| Method | Path | Auth | Handler | Notes |
|---|---|---|---|---|
| POST | `/api/auth/register` | none | `routers/auth.py:33-44` | Open self-registration; `extra="forbid"` (`schemas.py:11-33`); returns token. 409 on duplicate e-mail (account enumeration possible by design). |
| POST | `/api/auth/login` | none | `routers/auth.py:47-50` | Same 401 and same timing for unknown e-mail and wrong password (`routers/auth.py:20-31`). No rate limit. |
| POST | `/api/auth/token` | none | `routers/auth.py:53-56` | Form variant for `/docs`. |
| GET | `/api/auth/me` | JWT | `routers/auth.py:59-61` | |
| GET | `/api/models` | **none** | `routers/predictions.py:65-68` | Returns load errors verbatim (F-18). |
| POST | `/api/cases/validate` | JWT | `routers/cases.py:30-36` | Image checks; stores nothing. |
| POST | `/api/cases` | JWT | `routers/cases.py:43-95` | Validate → CV → optional NLP → `build_case` → insert `cases` row with image bytes. |
| GET | `/api/cases` | JWT | `routers/cases.py:98-114` | Own cases; `flagged`, `q` (image file name), paging. |
| GET | `/api/cases/{id}` | JWT | `routers/cases.py:124-126` | Owner only, 404 otherwise. |
| GET | `/api/cases/{id}/image` | JWT | `routers/cases.py:129-134` | Owner only; bytes as uploaded (EXIF intact). |
| DELETE | `/api/cases/{id}` | JWT | `routers/cases.py:137-142` | Hard delete, no audit. |
| POST | `/api/predictions/image` | JWT | `routers/predictions.py:71-94` | **Legacy**: no image checks, BMP allowed, `patient_label`, score in summary (F-03). |
| POST | `/api/predictions/report` | JWT | `routers/predictions.py:97-127` | Legacy; stores report text and `patient_label`. |
| GET | `/api/predictions` | JWT | `routers/predictions.py:130-145` | Legacy history. |
| GET | `/api/predictions/{id}` | JWT | `routers/predictions.py:155-157` | Full model output incl. scores. |
| DELETE | `/api/predictions/{id}` | JWT | `routers/predictions.py:160-164` | |
| GET | `/api/health` | none | `main.py:53-55` | Liveness only. |
| GET | `/{path}` | none | `main.py:65-85` | SPA static files; path traversal guarded (`main.py:80-81`), tested (`tests/test_deploy.py:209`). |
| GET | `/docs`, `/openapi.json` | none | FastAPI default | Public in production (F-19). |

The SPA calls only `register`, `login`, `me`, `models`, `cases/validate`, `cases` (create/list/get/image/delete) (`frontend/src/api.ts:257-284`). **`/api/predictions/*` is unreachable from the UI** but reachable through the API.

### 3.2 Reconstructed journeys (from code)

| Journey | How it works (FACT) | Assessment |
|---|---|---|
| Register / login / logout | `AuthPage.tsx` → `/api/auth/register` or `/login` → token in `localStorage` → `api.me()` on reload (`auth.tsx:27-35`). Logout = delete token client-side (`auth.tsx:17-20`); no server-side session end. | Working. Logout does not revoke the JWT (F-10). |
| Doctor workflow | There is no doctor concept; every account is the de-facto "clinician user". | `PARTIAL` vs target (§4). |
| Create case / upload | `NewCasePage.tsx`: choose file or camera (`CameraDialog.tsx`), report text, `same_exam` checkbox; draft kept in `CaseDraftProvider` across navigation (`caseDraft.tsx`). | Working. |
| Image validation | `POST /api/cases/validate` on selection; UI blocks "Analyse" until checks pass **and** the user ticks a liver confirmation (`NewCasePage.tsx:116-127`). Server repeats checks on create and refuses failures with 422 (`routers/cases.py:57-60`). | Working. The liver confirmation is **client-only** (F-07). Checks are heuristics and cannot reject CT/MRI (F-15). |
| AI inference | Synchronous, in-request, single worker (`deploy/start.sh:13-15`). CV must succeed or the case is refused with 503; NLP failure keeps the case with `report.status = "unavailable"` (`routers/cases.py:65-81`). | Fail-closed for CV. No processing state machine (QUEUED/RUNNING…), no retry record. |
| Report / NLP | `ModelService.analyze_report`: frozen `extract_liver_text` → `Pipeline.run_one` → `report_response` maps evidence offsets back to the original text and adds `lesion_statement` from parser v1.2 (`services.py:94-163`). | Working; provenance inaccuracy (F-02) and governance conflict (F-05). |
| Case Review | `CaseReviewPage.tsx`: flag banner, image card (label only, no score), report card with quoted evidence, notes, model details; tabs on small screens. | Working. Read-only: no physician review, decision, or release action exists. |
| Flags / evidence / uncertainty | Pipeline flags translated to field-linked messages; cross-check flag only when `same_exam` and image classified (`cases.py:126-161`). Unknown future flag codes are still shown (`tests/test_cases.py:197`). | `MATCH` for MVP-1 display rules. |
| History / search / filter / delete | `HistoryPage.tsx` → `GET /api/cases?flagged&q&limit&offset`; delete from Case Review with confirmation. | Working; search matches image file name only. |
| About / model status | `AboutPage.tsx` static model-card content (EN/AR) + live `GET /api/models` status. Version strings hardcoded (`AboutPage.tsx:81-85,134-138`). | Accurate content; versions not sourced from the AI package (F-08). |
| Account deletion / export | **Not implemented.** No endpoint, no UI. `API.md:126` says "Deleting a case or an account deletes its images"; the ORM cascade exists (`models.py:25-26`) but nothing deletes an account. | `MISSING`; doc/code mismatch (F-17). |
| Demo operations | `deploy/seed_demo.py` (seed/reset a demo account), `deploy/smoke_test.py` (sign up throwaway user, analyse, delete). | Operational tooling; touches live data only for its own accounts. |

Incomplete / mocked / duplicated / frontend-only features:
- **Duplicated:** `/api/predictions/*` (old single-model API) vs `/api/cases` (current). Two persistence models for the same AI outputs.
- **Frontend-only:** liver confirmation; route guard `RequireAuth` (UX only, correctly backed by server auth).
- **Mocked:** none in production code; tests use `FakeModels`.
- **Unreachable:** `/api/predictions/*` from the UI.

---

## 4. Current database and domain model

### 4.1 Tables (FACT — `models.py`, migration `0001`)

| Table | Columns (nullability) | Keys / indexes | Delete behaviour |
|---|---|---|---|
| `users` | `id` PK; `email` String(320) NOT NULL; `full_name` String(120) NOT NULL; `password_hash` String(100) NOT NULL; `created_at` tz NOT NULL | `ix_users_email` **unique** (case-insensitive uniqueness enforced in code by `func.lower`, `auth.py:38`, not by the index) | ORM `cascade="all, delete-orphan"` to cases and predictions (`models.py:25-26`) |
| `cases` | `id` PK; `user_id` FK→users NOT NULL; `image_name`, `image_type`, `image_sha256` NOT NULL; `image_data` LargeBinary (**nullable in DB**, required in ORM); `report_text` Text NULL; `same_exam` NOT NULL; `image_label` NULL; `image_status` NOT NULL; `report_status` NULL; `flag_count` NOT NULL; `flag_fields` JSON NOT NULL; `content` JSON NOT NULL; `created_at` NOT NULL | `ix_cases_user_id`, `ix_cases_created_at` | FK `ON DELETE CASCADE` (`0001:49`) |
| `predictions` | `id` PK; `user_id` FK NOT NULL; `kind`, `status`, `summary` NOT NULL; `patient_label` String(120) NULL; `score` Float NULL; `needs_review` NOT NULL; `input_name`, `input_sha256`, `input_text` NULL; `result` JSON NOT NULL; `created_at` NOT NULL | `ix_predictions_user_id`, `ix_predictions_created_at` | FK `ON DELETE CASCADE` (`0001:70`) |

Migration history: one revision, `0001` (10 Dec 2026), plus the "adopt a `create_all` database" path that stamps `0001` when the exact baseline columns exist (`migrate.py:38-48,67-82`). Baseline assumption: the live Neon database is at `0001` (`DEPLOY.md`, "Database migrations").

Observations (FACT):
- `cases.content` is a mutable JSON snapshot mixing **AI outputs** (`image.result`, `report.result`) and **presentation** (messages, labels, flags). Nothing currently updates it, but nothing prevents it either.
- Denormalized list columns (`image_label`, `flag_count`, `flag_fields`) are copies of `content`.
- No `updated_at`, no soft-delete, no actor columns, no version columns.

### 4.2 Mapping to the target domain (baseline §2.2)

| Baseline entity | Current counterpart | Status | Notes |
|---|---|---|---|
| User | `users` | `PARTIAL` | Missing `primary_role`, `account_status`, `last_login_at`, `updated_at`, normalized-email constraint. |
| DoctorProfile | — | `MISSING` | |
| DoctorVerification | — | `MISSING` | |
| CoordinatorProfile | — | `MISSING` | Phase 2/3; `NOT_APPLICABLE` to MVP-1. |
| PatientProfile | — (free-text `predictions.patient_label`) | `CONFLICT` | A free-text label is exactly what constitution §8 forbids as a patient relationship. Cases deliberately have no patient. |
| ConsentRecord | — | `MISSING` | |
| CareLink | — | `MISSING` | |
| PatientEligibilityReview / RegistryEnrollment | — | `MISSING` | Phase 2, approval-gated. |
| Encounter | — | `MISSING` | Phase 2. |
| Case / CaseReview | `cases` | `PARTIAL` | Matches the "private doctor research case" (`owner_doctor_id` = `user_id`, `patient_id` = null, D-05). Missing `case_type`, release/review state, `patient_id`, `care_link_id`, `submitted_at`. |
| ImagingStudy | — (implicit in `cases`) | `MISSING` | Modality/date/source not captured. |
| ImageAsset | `cases.image_*` columns | `PARTIAL` | Has name, MIME, SHA-256, bytes. Missing private storage key, dimensions, modality-validation result, uploader, metadata stripping. Bytes in DB. |
| RadiologyReport | `cases.report_text`, `predictions.input_text` | `PARTIAL` | Original text kept separately from extraction (good). No language, source type, or own ID. |
| NLPExtraction | `cases.content.report.result`, `predictions.result` | `PARTIAL` | Payload, evidence spans, flags and `versions` are kept; not a separate immutable row; provenance inaccurate (F-02). |
| AIInference | `cases.content.image.result`, `predictions.*` | `PARTIAL` / `CONFLICT` | No inference ID, artifact checksums, preprocessing/calibration version, input hash linkage, status taxonomy, timestamp distinct from case. Stored inside a mutable document. |
| ClinicalReview | — | `MISSING` | Case Review is read-only today. |
| ClinicalDecision | — | `MISSING` | |
| PatientReport / ReportRevision | — | `MISSING` | |
| LabObservation | — | `MISSING` | Phase 2. |
| SurveillanceCycle / Appointment | — | `MISSING` | Phase 2. |
| Notification | — | `MISSING` | Phase 3. |
| AuditEvent | — | `MISSING` | |
| ModelVersion | `services.IMAGE_MODEL` / `REPORT_MODEL` dicts, `cases.IMAGE_MODEL_DETAILS`, `AboutPage` strings | `PARTIAL` | Hardcoded display strings, not a catalogue; no release/validation status. |
| (legacy) Prediction | `predictions` | `NOT_APPLICABLE` | No target counterpart; to be frozen and retired (§10.3, N-01). |

### 4.3 How `Case` and `Prediction` should evolve (RECOMMENDATION)

- **Keep `cases` as the Case aggregate root**; do not rename or split the table in place. Evolve additively: nullable `patient_id`, `care_link_id`; `case_type` (`research` default); `visibility_state` (`PRIVATE` default for every existing row); `review_state` (`NOT_STARTED` default); `updated_at`.
- **Introduce `ai_inferences`** (immutable, one row per model run, FK `case_id`) and **backfill** one row per existing case per model from `content.image.result` / `content.report.result`, with provenance fields set to the values that are actually known and `provenance_completeness = "legacy_partial"` for what is not. Never invent checksums for legacy rows.
- Keep `cases.content` as a **legacy presentation snapshot** that the current UI reads, so the existing workflow keeps working; new code reads AI outputs from `ai_inferences`. Retire `content` only after the UI reads the new structure and a migration test proves parity.
- **Move image bytes to an `image_assets` table** (then to private object storage) in a later, separate migration; keep `cases.image_data` readable until the copy is verified.
- **Freeze `predictions`**: stop new writes (feature flag), keep owner read/delete, then offer export/deletion and drop only after a documented retention decision (N-01). Do not map `patient_label` into any patient entity.

---

## 5. Security, privacy and clinical-risk findings

No finding below was tested against the deployed system. All come from static inspection of commit `4114e6d`.

### CRITICAL

None found by static inspection.

### HIGH

| ID | Finding | Evidence | Risk | Recommendation |
|---|---|---|---|---|
| F-01 | **AI inference is not an immutable, traceable record.** The CV output carries only `model` (a display name); artifact checksums, `calibration.json` hash, preprocessing version, inference ID and inference timestamp are not stored. Outputs live inside the mutable `cases.content` JSON with presentation text. | `services.py:87-91`, `cases.py:44-56`, `models.py:51-77` | Violates constitution §5 "Model Versioning" (an MVP-1 rule). A future model bump could not be distinguished in history. | Slice 1: `ai_inferences` table + AI adapter that records full provenance; checksums read from the AI package's own frozen files, not re-implemented. |
| F-02 | **NLP provenance is inaccurate.** The Platform runs the frozen `extract_liver_text` on the full report before the pipeline, but the stored record's `versions.liver_text` says `"not run (liver-only input)"`, and the filter's version is not recorded anywhere. | Platform `services.py:158-163`; AI `nlp/pipeline.py` `Pipeline.versions()` (`liver_text="not run (liver-only input)"`); AI `docs/nlp/phase9_pipeline.md` "Decided 7 December 2026 … pipeline 1.2 does not run the liver-text filter" | Provenance claims something false; audit of a result would be wrong. | Record `upstream_preprocessing = {liver_text_filter: <version/hash>}` alongside the untouched AI record. Ask the AI owner whether the AI package should expose the filter's version (N-09). Do not edit the AI record. |
| F-03 | **Legacy `/api/predictions/*` path bypasses the safety path.** `POST /api/predictions/image` skips `validate_image` (no blur/layout/resolution checks), accepts BMP, stores a free-text `patient_label`, and puts "P(HCC) 97%" into `summary`; `GET /api/predictions/{id}` returns raw scores. The SPA no longer uses it. | `routers/predictions.py:21,71-94,97-127`; `api.ts:257-284` (no predictions calls) | Clinical-safety and data-minimization bypass reachable by any account; encourages patient labels; contradicts "no score shown" design. | Slice 1: put writes behind a disabled-by-default setting (410/404 when off), keep read/delete for owners; decide retirement (N-01). |
| F-04 | **Persistent storage of clinical images and report text on a public demo with open registration.** Image bytes (EXIF and any burned-in header text intact) and report text are stored in Neon with no retention limit; the MVP-1 "no permanent storage of identifiable real-patient data" rule is enforced only by a UI hint. | `models.py:66-67`; `routers/cases.py:84-91,129-134`; `frontend/src/i18n.tsx:47`; `DEPLOY.md` (public Space, Neon) | Ultrasound frames commonly carry burned-in patient identifiers; a real-patient upload would be kept indefinitely by a third-party host. | Slice 2 (MVP data protection): configurable retention/auto-expiry for demo cases, EXIF/metadata stripping on store, explicit upload attestation recorded server-side, decision on whether the public Space stays open for registration (N-03, N-12). |
| F-05 | **Platform-side presence derivation not in the Phase 8/9 routing.** `lesion_statement` calls parser v1.2's own presence decision and the Case review shows "The report states there is no lesion" from it; Phase 8 routed presence to P1 only. The About page itself says this distinction "is required before release and is not finished yet". | `services.py:94-116`; `cases.py:65-83`; AI `phase9_pipeline.md` "The routing"; `AboutPage.tsx:78` | Constitution §5 NLP rule: routed pipeline must not change without a registered evaluation. The derivation adds an unevaluated clinical-facing field. It does not overwrite P1 (P1 stays in `result`). | DECISION NEEDED (N-02, AI owner). Options: move it into LiverSira-AI as an evaluated, versioned output; keep it labelled `RESEARCH_ONLY`; or remove it. Until decided, keep behaviour (existing workflow) but label its source explicitly. |
| F-06 | **No role, account status or doctor verification.** Anyone who registers gets full clinician-equivalent access to raw AI outputs (API returns `image.result.p_hcc`, `report.result.presence_score`). | `models.py:16-26`; `routers/auth.py:33-44`; `cases.py:54-55`; `CaseOut` (`schemas.py:134-142`) | Acceptable only for research/synthetic data. Blocks every Phase 2 slice. | Slices 3–4: additive `role`, `account_status`, doctor profile + verification; legacy-account policy (N-06). |
| F-07 | **Organ (liver) confirmation is client-only.** The UI requires a tick, but it is not sent or stored; API clients skip it. | `NewCasePage.tsx:29,118`; `api.ts:272-277`; `routers/cases.py:43-50` | The only organ check in the system is not part of the record or the server gate. | Slice 1: add `liver_confirmed` form field, require it server-side for new cases, store it on the case/inference input record. |

### MEDIUM

| ID | Finding | Evidence | Recommendation |
|---|---|---|---|
| F-08 | **AI logic duplicated in the Platform.** The colour rule is re-implemented (`COLOR_SPREAD`, `MAX_COLORED_FRACTION` copied) without the AI's near-black clamp, so the two can disagree on edge cases; model descriptions and versions are hardcoded strings in three places. | `validation.py:39-59` vs AI `cv/calipers.py` and `cv/data/preprocessing.py:130-138`; `cases.py:17-18`; `services.py:20-29`; `AboutPage.tsx:81-85,134-138` | Import the AI's function and constants; serve model metadata from the adapter (Slice 1). Keep Platform-only heuristics (blur, layout) clearly labelled as Platform pre-checks with their own version. |
| F-09 | **Authorization is per-router, not a policy layer.** Two copies of `_own()`; queries filter by `user_id` inline. | `routers/cases.py:106,117-121`; `routers/predictions.py:137,148-152` | Slice 3: `liversira_api/policies/` deny-by-default functions used by a service layer; tests per policy. |
| F-10 | **Session handling.** JWT has no `jti`, `aud`, `iss`, role or token version; no server-side revocation; 12 h lifetime; token in `localStorage`; no CSP or other security headers; logout is client-only. Changes to a user (future role/status) would not take effect until expiry unless re-read from DB. | `security.py:23-36`; `config.py:26`; `api.ts:198-202`; `main.py:45-46` | Re-read user + status on every request (already reads the row, `deps.py:41`); add `token_version` on users for revocation; add security headers; decide cookie vs storage (N-07). |
| F-11 | **No rate limiting or lockout** on login/register. | `routers/auth.py` | Add a small in-process or proxy-level limiter; audit failed logins (Slice 3). |
| F-12 | **No audit trail.** | — | `audit_events` append-only table and service (Slice 3 onward). |
| F-13 | **Runtime drift from the AI package's tested environment** on the public Space: torch 2.13.0 / torchvision 0.28.0 / pydantic 2.12.5 vs AI pins 2.15.0 / 0.29.2 / 2.14.2; CPU vs GPU numeric differences up to ~3×10⁻⁴ (documented). | `deploy/huggingface/make_space.py:35`; AI `model_card.md` "CPU vs GPU" | Record the runtime (torch version, device) in each inference row; AI owner to accept or reject the drift (N-09). |
| F-14 | **Hard delete** of cases; no audit, no retention policy. | `routers/cases.py:137-142` | Fine for MVP research; for Phase 2 clinical records, replace with policy-driven retention (D-08). |
| F-15 | **Modality validation is heuristic and cannot reject CT/MRI**; cropped/zoomed frames only warn. The model card states the colour check is not a modality classifier. | `validation.py:204-219`; `API.md:112`; AI `model_card.md` limitation 7 | Constitution §5: fail safely when modality validation is uncertain. DECISION NEEDED (N-08): which warnings must become refusals, or whether a modality model is required before any non-research use. |
| F-16 | **NLP runs on ultrasound report text** although every NLP number is on CT reports; caveat is shown. | `explain.py:22-27`; AI `phase9_pipeline.md` "Scope" | Keep as `RESEARCH_ONLY` with the caveat; never claim ultrasound accuracy. Decision on scope (N-11). |
| F-17 | **Doc/code mismatch on account deletion**; no export endpoint. | `API.md:126`; no endpoint in `routers/auth.py` | Fix the doc in Slice 0; implement deletion/export with retention policy later. |

### LOW

| ID | Finding | Evidence |
|---|---|---|
| F-18 | `GET /api/models` is unauthenticated and returns exception text (paths) from failed loads; 503 messages include exception text. | `routers/predictions.py:65-68`; `services.py:58-61`; `routers/cases.py:68-69` |
| F-19 | `/docs` and `/openapi.json` are public in production. | `main.py:31` (FastAPI defaults) |
| F-20 | `ILIKE` search does not escape `%`/`_`. | `routers/cases.py:109-110`; `routers/predictions.py:140-141` |
| F-21 | `--forwarded-allow-ips "*"` trusts any proxy header. | `deploy/start.sh:14-15`; `deploy/huggingface/app.py:81-82` |
| F-22 | Containers fall back to SQLite in `/tmp` when no DB URL is set (documented warning). | `deploy/start.sh:6-8`; `deploy/huggingface/app.py:60-63` |
| F-23 | Case-insensitive e-mail uniqueness is enforced in code, not by a DB constraint (race between two registrations differing only by case is theoretically possible; e-mails are lower-cased on insert, `auth.py:37`). | `routers/auth.py:37-40`; `0001:31` |

### Positive controls verified (FACT)

- Ownership enforced on every case/prediction read, image download and delete, with 404 for other users' IDs; covered by tests (`tests/test_cases.py:250-276`, `tests/test_api.py:246-262`).
- Generic 500 handler without stack traces in responses (`main.py:48-51`); logs contain method and path only, not bodies.
- Upload limits: byte size (`read_upload`), pixel count and decompression-bomb guards (`routers/predictions.py:37-62`, `validation.py:134-144`).
- CORS limited to configured origins, no credentials (`main.py:45-46`).
- Production refuses a missing or short JWT secret (`config.py:45-51`) and an un-migrated DB.
- Non-root container user (`Dockerfile:23,38`); NLP report text is never sent to third-party LLMs (AI `phase9_pipeline.md` "Running it"; About page).

---

## 6. AI integration assessment

| Question | Finding | Status |
|---|---|---|
| Import, process, or service? | In-process Python import of `liversira_ai` from the `ml/` submodule (`services.py:71-84`). | `MATCH` (no premature microservice) |
| Versions and artifacts pinned? | Submodule pinned to `dc075d9`; AI checks CV checkpoint hashes against `calibration.json` (`cv/inference.py:61-76`) and NLP files against the Phase 8 freeze (`nlp/pipeline.py:305-311`); deploy checks NLP release assets against the freeze (`make_space.py:97-111`). | `MATCH` for loading; `MISSING` for recording per inference (F-01) |
| Preprocessing / calibration / thresholds preserved? | CV preprocessing, temperature and threshold all run inside the AI package; Platform does not touch them. Explanation text reads `p_hcc` and `threshold` from the result (`explain.py:48-61`). | `MATCH` |
| Duplicated AI logic? | Colour rule copied into `validation.py` (F-08); parser v1.2 called directly for `lesion_statement` (F-05); `map_span` imported from the pipeline module (coupling to an internal helper). | `PARTIAL` |
| Model load failure | Lazy load with remembered error; CV unavailable → 503, case not saved (`tests/test_cases.py:228`); NLP unavailable → case saved with `report.status = "unavailable"` (`tests/test_cases.py:207-226`). | `MATCH` (fail closed) |
| Rejected inputs | Server-side checks refuse failures before the model (`tests/test_cases.py:376`); AI also rejects coloured frames (`status: "rejected"`, no class) and the Platform shows "Not analysed". | `MATCH` for colour; `PARTIAL` for modality (F-15) and organ (F-07) |
| Inference provenance stored | NLP `versions` block is stored inside `content`; CV has name only; no inference ID/timestamp/input hash linkage. | `PARTIAL` (F-01, F-02) |
| Immutability | No update path exists, but storage is a mutable JSON column; re-analysis creates a new case. | `PARTIAL` |
| `not_ready`, abstention, evidence, flags | `fields` pass through unchanged; `not_ready` never populated; evidence offsets mapped to the original text, unmapped spans dropped (AI rule); all non-info flags shown; unknown flags shown generically. | `MATCH` |
| AI output vs physician review/decision | No physician review/decision exists, so they are not conflated — but they also cannot be recorded. | `MISSING` (Phase 2 slice 6) |
| Patient exposure to raw output | No patient role exists. The API returns raw outputs to every account (F-06); the SPA hides scores. | `NOT_APPLICABLE` today; becomes a hard requirement in slice 6 |
| Grad-CAM | Not requested, not stored, not shown (`API.md:76-78`, `explain.py:1-6`). | `MATCH` |
| Claims of validation | None. Disclaimers on every screen (`Layout.tsx:7-17`), About page reproduces the model card's limits accurately (aspect swap 11.3%, corners AUC 0.973, no external test). | `MATCH` |
| Status taxonomy (succeeded / rejected_input / failed / not_ready / abstained) | CV: `ok` / `rejected`; case: 503 on failure (nothing stored); NLP field statuses `extracted` / `abstained` / `not_ready`; report part `ok` / `unavailable`. No stored `failed` attempt. | `PARTIAL` |

**Target boundary (RECOMMENDATION).** A `liversira_api/ai/` package with:
- `contracts.py` — Platform-owned, versioned Pydantic response schemas (`CvInferenceV1`, `NlpExtractionV1`) that wrap, not reshape, the AI outputs, plus `status` ∈ {`succeeded`, `rejected_input`, `failed`, `not_ready`, `abstained`}.
- `adapter.py` — the only module that imports `liversira_ai`; returns the contract plus a `provenance` block built from the AI package's own frozen files (checkpoint hashes from `calibration.json`, `calibration.json` hash, `config.yaml` hash, preprocessing version, pipeline `versions`, liver-text filter version, AI git commit of the submodule, torch version, device).
- `registry.py` — reads `ModelVersion` rows / the AI package metadata so the About page and Case review stop hardcoding strings.

Open items for the AI owner: an official public function for evidence-span mapping (instead of importing `map_span`), an exposed liver-text filter version, and an exported `colored_fraction`-with-clamp helper for pre-checks (N-09).

---

## 7. Requirements traceability matrix

Requirement IDs are this audit's; "Baseline §" refers to LSA-ARCH-BASELINE-001 v1.0, "C§" to the constitution.

| Req ID | Baseline § | Requirement | Current evidence | Status | Gap / risk | Proposed action | Phase / gate |
|---|---|---|---|---|---|---|---|
| R-ID-01 | 1.3, 2.3 | Four roles: DOCTOR, COORDINATOR, PATIENT, SYSTEM_ADMIN; one primary role per user | `users` has no role (`models.py:16-23`) | MISSING | All users equivalent | Add `primary_role` (S3) | S3; Phase 2 for non-doctor roles |
| R-ID-02 | 1.3, 3.2 | SYSTEM_ADMIN never publicly registrable; provisioned out-of-band | No admin concept; registration takes no role (`schemas.py:11` `extra="forbid"`) | PARTIAL | Must stay true when roles are added | CLI provisioning command; registration ignores/forbids role | S3 |
| R-ID-03 | 2.5, 3.3.8 | Role/status checked server-side on every request; not from JWT claims alone | User row re-read per request (`deps.py:40-44`); no status | PARTIAL | No status/role to check | Add `account_status`, check in `current_user`; `token_version` | S3 |
| R-DV-01 | 2.2, 4.1 | Doctor verification with history, reviewer, reason; pending/rejected doctors blocked from patient resources | — | MISSING | | `doctor_profiles`, `doctor_verifications`, admin review endpoints | S4 (Phase 2 gate for real use) |
| R-DV-02 | 4.1 | Legacy accounts not silently verified | — | MISSING | Existing demo accounts | Legacy policy (N-06): role DOCTOR, verification `NOT_SUBMITTED`, PRIVATE research cases only | S3 |
| R-CO-01 | 1.3, 3.2 | Coordinator: operational only; no clinical authority | — | MISSING | | Design only until Phase 2/3 approval | S7, `PENDING_APPROVAL` |
| R-PT-01 | 2.2 | PatientProfile with internal ID, minimal fields, optional portal account | — (free-text `patient_label`) | CONFLICT | Free-text label as patient reference | Freeze legacy label; `patient_profiles` | S5, `PENDING_APPROVAL` |
| R-CN-01 | 2.2, 4.7 | Consent: explicit, versioned, purpose-specific, withdrawable | — | MISSING | | `consent_records` | S5, `PENDING_APPROVAL` |
| R-CL-01 | 2.2, 4.2 | CareLink state machine; active link required; revocation blocks immediately | — | MISSING | | `care_links` + policy + tests | S5, `PENDING_APPROVAL` |
| R-EL-01 | 2.2, 4.3 | Physician eligibility review, never automatic | — | MISSING | | `eligibility_reviews` | S8, `PENDING_APPROVAL` (criteria need physician approval) |
| R-RE-01 | 2.2, 4.3 | RegistryEnrollment separate from eligibility and from case status | — | MISSING | | `registry_enrollments` | S8, `PENDING_APPROVAL` |
| R-CS-01 | 2.2 (Case), D-05 | Case owned by doctor; private research case with null patient | `cases.user_id`, no patient (`models.py:51-77`) | PARTIAL | No `visibility_state`, `case_type`, `patient_id` | Additive columns, default PRIVATE | S1/S6 |
| R-CS-02 | 2.2 | ImagingStudy and ImageAsset separate; private storage; content hash; dimensions; modality validation result | Image columns on `cases`; bytes in DB | PARTIAL | | `image_assets` table, then object storage | S2, S6 |
| R-CS-03 | 2.2 | RadiologyReport kept separate from NLP extraction | `cases.report_text` separate from `content.report.result` | PARTIAL | No own entity | `radiology_reports` table | S6 |
| R-CS-04 | 2.2 | Encounter (longitudinal) | — | MISSING | | | S8, `PENDING_APPROVAL` |
| R-AI-01 | 5.1, C§5 | Versioned AI adapter; no duplicated algorithms | In-process `ModelService` (`services.py`) | PARTIAL | Duplication (F-08, F-05) | `liversira_api/ai/` adapter | S1 |
| R-AI-02 | 5.3 | NLP: frozen routing preserved; `not_ready` never filled; flags/evidence preserved; no silent reconciliation | `cases.py:102-118`; AI record stored | PARTIAL | F-05 derivation | Decision N-02 | S1 |
| R-AI-03 | 5.4, C§5 | Every inference traceable (IDs, versions, checksums, preprocessing, threshold, timestamp, input type/validation, correlation ID) | Partial NLP versions; CV name only | PARTIAL | F-01, F-02 | `ai_inferences` with provenance | S1 |
| R-AI-04 | 2.1.4, 4.4 | AI inference immutable; re-run = new attempt | Mutable JSON; no re-run | PARTIAL | | Insert-only table; DB trigger or app guard | S1 |
| R-AI-05 | C§5 | Missing/corrupt model fails closed | `services.py:42-62`; tests | MATCH | | Keep; record `failed` attempts | S1 |
| R-AI-06 | 5.2 | Grad-CAM not shown to users | Not requested or shown | MATCH | | Keep | — |
| R-AI-07 | 5.2, C§5 | Reject unsupported inputs; fail safe when modality uncertain | Colour/blur/layout checks; CT/MRI not rejected; organ check client-only | PARTIAL | F-07, F-15 | Server-side organ attestation; decision N-08 | S1 / N-08 |
| R-RV-01 | 2.2, 4.4C | ClinicalReview record: who reviewed what, when | — | MISSING | | `clinical_reviews` | S6 |
| R-RV-02 | 2.2 | ClinicalDecision physician-owned with history | — | MISSING | | `clinical_decisions` | S6 (patient-associated: `PENDING_APPROVAL`) |
| R-RV-03 | 2.2, 4.4A, D-09 | PatientReport with immutable revisions | — | MISSING | | `patient_reports`, `report_revisions` | S6, `PENDING_APPROVAL` |
| R-SER-01 | 2.5, 3.3.7, 4.4 | Patient serializers are explicit allowlists; no raw AI | No patient API; `CaseOut` carries raw results | MISSING | | Separate patient schema module + leak tests | S6 |
| R-SV-01 | 2.2, 4.5 | Surveillance cycles with physician-approved protocol | — | MISSING | | | S9, `PENDING_APPROVAL` (D-10) |
| R-AP-01 | 2.2, 4.6 | Appointments | — | MISSING | | | S9, `PENDING_APPROVAL` |
| R-LB-01 | 2.2 | LabObservation with units and times; missing stays missing | — | MISSING | | | S8, `PENDING_APPROVAL` |
| R-NT-01 | 2.2 | Notifications respecting consent | — | MISSING | | | S10, Phase 3 |
| R-AU-01 | 2.2, C§11 | Append-only audit events | — | MISSING | F-12 | `audit_events` | S3 onward |
| R-DP-01 | 2.1.6, C§10 | Private storage, no public URLs, short-lived access | Authenticated byte endpoint, `no-store`; bytes in DB | PARTIAL | Not object storage; no signed URLs | Storage abstraction (S2), object storage before Phase 2 | S2 |
| R-DP-02 | C§10 | Validate content/MIME/size; strip metadata | Content validated (PIL), size limits; metadata kept | PARTIAL | F-04 | Strip EXIF/ancillary chunks on store | S2 |
| R-DP-03 | 6, C§10 | Retention, export, deletion policy | Case delete only; no account delete/export | MISSING | F-04, F-17 | Demo retention (S2); policy for Phase 2 (D-08) | S2 / Phase 2 |
| R-DP-04 | 2.1.7, C§10 | Pseudonymous IDs for AI processing | AI receives only image/text, no user identity | PARTIAL | No patient IDs exist yet | Keep AI calls identity-free; pseudonymous `patient_ref` later | S5 |
| R-DP-05 | C§10 | No medical info in logs/errors | Logs method+path; `log.exception` on report failure may include stack frames | PARTIAL | Verify exception messages never include report text | Log hygiene test | S1 |
| R-DP-06 | 6 | Encryption in transit and at rest | HTTPS via host; Neon at-rest per provider (UNKNOWN, not verified) | UNKNOWN | | Document host guarantees; app-level encryption decision (N-04) | Phase 2 gate |
| R-SEC-01 | 3.3.1–3.3.5 | Deny-by-default central policies | Per-router checks | PARTIAL | F-09 | `policies/` | S3 |
| R-SEC-02 | 3.3.4 | Non-disclosing 404 | Implemented for cases/predictions | MATCH | | Keep in policy layer | — |
| R-SEC-03 | 2.5 | Privileges not gained via JSON/URL/JWT | No privileges exist; `extra="forbid"` on bodies | PARTIAL | | Tests per role in S3 | S3 |
| R-I18N-01 | C§12 | Arabic and English with correct RTL | `i18n.tsx` EN/AR, `dir` switching (`i18n.tsx:501-525`) | MATCH | | Keep for new screens | — |
| R-TST-01 | C§13 | Authorization, cross-patient, revocation, leak, migration, adapter contract, E2E tests | Cross-user, migration, deploy, design-case tests exist; no adapter contract, no E2E browser tests | PARTIAL | | Add per slice (§11) | each slice |
| R-DEP-01 | C§15 | Engineering gate: monitoring, backup/restore, runbooks | Smoke test, health endpoint, migration safety; no backup/restore runbook, no monitoring | PARTIAL | | Runbooks (S10) | S10 |
| R-MV-01 | 2.2 | ModelVersion catalogue with validation/release status | Hardcoded strings | PARTIAL | F-08 | `model_versions` table seeded from the AI package; status `RESEARCH_ONLY` | S1 |

---

## 8. Target architecture recommendation (on the current stack)

Keep FastAPI + SQLAlchemy + Alembic + React/Vite. Do not introduce new frameworks or services. Evolve the backend package into explicit modules (a modular monolith), each with `models.py`, `schemas.py`, `service.py`, `router.py`, and policies under one shared package:

```
backend/src/liversira_api/
  core/            config, db, security (existing files move here later; no big-bang move)
  identity/        users, roles, account status, doctor profile + verification, admin provisioning
  policies/        deny-by-default permission functions (pure, unit-tested)
  audit/           append-only audit events + service
  ai/              adapter, contracts, registry (the only importer of liversira_ai)
  cases/           Case aggregate: image assets, reports, inferences, reviews, decisions, patient reports
  storage/         ImageStorage protocol: DatabaseStorage (today) → ObjectStorage (later)
  registry/        patient profiles, consent, eligibility, enrollment          (Phase 2, feature-flagged)
  care/            care links + invitations                                   (Phase 2, feature-flagged)
  surveillance/    encounters, labs, cycles, appointments                      (Phase 2, feature-flagged)
  notifications/                                                               (Phase 3)
```

Principles:
- Routers stay thin: parse → call service → serialize with a role-specific schema.
- Services take an explicit `Actor` (user id, role, status, verification) resolved server-side, and call policies before every read and write.
- Patient-facing schemas live in their own module and are allowlists; a test fails if any field name from AI contracts appears in them.
- Feature flags in `Settings` for every gated capability (default off), and a single `/api/capabilities` read so the SPA does not hardcode gates.
- Move files incrementally, one slice at a time, with no behaviour change in the moving commit.

Frontend: add role-aware route groups (`/doctor/*`, `/patient/*`, `/coordinator/*`, `/admin/*`) as UX only, driven by `/api/auth/me` returning role and capabilities; keep the current pages as the doctor research workspace.

---

## 9. Staged implementation plan

Re-ordering against the suggested sequence: the evidence puts **AI provenance and MVP data protection before roles**, because they are MVP-1 rules that apply to the system that is live today, while roles/verification/CareLink are Phase 2 capabilities that need approvals before real use. Phase 2 slices can still be built and tested with synthetic data behind default-off flags (baseline §1.4 allows synthetic/demo flows).

### Slice 0 — Baseline, decisions and characterization tests (no behaviour change)

- **Objective / value:** Make the repo the source of truth; lock today's behaviour with tests before anything moves.
- **Prerequisites:** None.
- **Backend:** none in `src/`. Add `backend/tests/test_characterization.py` (snapshot of `CaseOut` for design cases C1–C6 and of the endpoint list from `app.routes`).
- **Frontend:** none.
- **Docs:** add `docs/architecture/LIVERSIRA_DOMAIN_AND_WORKFLOW_BASELINE.md` (the supplied baseline, with RC-3 noted as an amendment proposal), `docs/adr/0001-modular-monolith.md`, `docs/adr/0002-case-evolution.md`, this report; fix `API.md:126` (F-17).
- **DB / API:** none.
- **Authorization:** unchanged.
- **Tests:** characterization tests above.
- **Acceptance:** full backend and frontend suites pass unchanged; docs merged.
- **Rollback:** revert the docs commit.
- **Gates:** product owner approval of the baseline text as committed.
- **Risks / questions:** none beyond the decision register.

### Slice 1 — AI integration boundary and immutable inference provenance (MVP-1)

- **Objective / value:** Every analysis is traceable to exact model artifacts; AI outputs are stored once and never edited; one place imports the AI package.
- **Prerequisites:** Slice 0; AI-owner answer on F-05 (N-02) can come later — keep current display, labelled.
- **Backend (likely files):**
  - new `src/liversira_api/ai/__init__.py`, `ai/adapter.py`, `ai/contracts.py`, `ai/registry.py`;
  - `services.py` (becomes a thin shim over `ai/adapter.py`, kept for the `Models` protocol used by tests);
  - `routers/cases.py` (write `ai_inferences` rows in the same transaction as the case; accept `liver_confirmed`);
  - `validation.py` (call the AI's colour helper instead of the copy; version the Platform pre-checks as `image_checks_v1`);
  - `models.py` (new `AIInference`, `ModelVersion`; new nullable columns on `Case`);
  - `routers/predictions.py` (writes behind `LIVERSIRA_LEGACY_PREDICTIONS_ENABLED`, default false; reads/deletes stay);
  - `routers/predictions.py:65-68` (`/api/models`: return availability without internal error text; detail only in logs).
- **Frontend:** `src/api.ts` (`createCase` sends `liver_confirmed`); `AboutPage.tsx` reads versions from `/api/models` instead of hardcoded rows (keep the model-card prose).
- **Database / migration `0002` (additive only):**
  - `ai_inferences(id uuid pk, case_id fk cases ON DELETE CASCADE, kind cv|nlp, status, model_name, model_version, artifact_checksums json, preprocessing_version, calibration_version, pipeline_versions json, upstream_preprocessing json, input_sha256, input_validation json, runtime json(torch, device), output json, ai_repo_commit, created_at, correlation_id, provenance_completeness)`, insert-only;
  - `model_versions(id, name, version, artifact_checksum, model_card_ref, validation_status default 'RESEARCH_ONLY', release_status, created_at)`;
  - `cases`: add nullable `liver_confirmed bool`, `visibility_state` (server default `PRIVATE`), `case_type` (server default `research`), `updated_at`;
  - data migration: one `ai_inferences` row per existing case and model from `content`, `provenance_completeness='legacy_partial'`, checksums null (never invented).
- **API changes:** `POST /api/cases` gains required `liver_confirmed` (422 if false/missing; the SPA always sends it); `CaseOut` gains `inferences: [{id, kind, status, model_version}]` (additive). `/api/predictions` POSTs return 404 when the flag is off.
- **Authorization:** unchanged (owner only); inference rows are reachable only through their case.
- **Tests:** adapter contract tests with fakes and, where model files exist, a real-model smoke test marked optional; provenance completeness (every new row has checksums, versions, input hash); immutability (no update/delete path except case cascade); legacy backfill migration test on SQLite and PostgreSQL; `/api/models` no longer leaks paths; organ attestation required; legacy predictions writes disabled; log-hygiene test (report text never in log records on reader failure).
- **Acceptance:** existing C1–C6 and characterization tests pass unchanged; every new case has ≥ 1 `ai_inferences` row with complete provenance; About page shows versions from the server.
- **Rollback:** `0002` downgrade drops new tables/columns (legacy `content` untouched, so the old code still works); feature flag restores legacy writes.
- **Gates:** engineering only (MVP-1). AI owner sign-off on the provenance fields and on F-02 wording.
- **Risks / open questions:** N-02 (parser-v1.2 display), N-09 (filter version exposure, runtime drift).

### Slice 2 — MVP data protection for the research demo

- **Objective / value:** Make "no permanent storage of identifiable real-patient data" enforced by the system, not by a hint.
- **Prerequisites:** Slice 1; decisions N-03 and N-12.
- **Backend:** new `storage/` package (`ImageStorage` protocol, `DatabaseStorage` implementation); `image_assets` table; metadata stripping on store (re-encode PNG/JPEG without EXIF/text chunks, keep original SHA-256 of the upload for provenance); retention job/command `python -m liversira_api.retention` that deletes demo cases older than `LIVERSIRA_DEMO_RETENTION_DAYS`; server-recorded upload attestation (synthetic/de-identified) on the case.
- **Frontend:** `NewCasePage.tsx` attestation checkbox (server-enforced); History shows the expiry date.
- **DB:** migration `0003`: `image_assets`, copy bytes from `cases.image_data` (verify hashes), keep the old column until a later contract migration.
- **API:** `GET /api/cases/{id}/image` served via storage abstraction (same contract); new `DELETE /api/auth/me` (account deletion with cascade) and `GET /api/auth/me/export` (own data, JSON + images zip) — both research-scope.
- **Authorization:** owner only; tests for cross-user on new endpoints.
- **Tests:** EXIF removed; hash recorded; retention deletes only expired rows; account deletion removes images; export contains only own data.
- **Acceptance:** live demo stores no image metadata; retention enforced; docs updated (`API.md`, `DEPLOY.md`).
- **Rollback:** storage abstraction falls back to DB column; retention job is opt-in by setting.
- **Gates:** product owner on retention period and on keeping open registration (N-03).
- **Risks:** burned-in pixel text is not removed by metadata stripping (N-12).

### Slice 3 — Identity foundation: roles, account status, audit, policy layer

- **Objective:** Additive identity model and deny-by-default policies, without changing what current users can do.
- **Prerequisites:** Slice 1; N-06 (legacy accounts), D-12.
- **Backend:** `identity/` (move `User` logic, add `primary_role`, `account_status`, `token_version`, `last_login_at`), `policies/cases.py` (replaces `_own()`), `audit/` (`audit_events`), admin provisioning CLI (`python -m liversira_api.identity.provision_admin`), `deps.py` (`Actor` dependency checks status + token version), rate limiting on auth routes, security headers middleware, `/docs` disabled in production unless a setting enables it.
- **Frontend:** `auth.tsx` stores role/capabilities from `/api/auth/me`; no new screens.
- **DB:** `0004`: `users.primary_role` (server default `DOCTOR` for all existing rows), `users.account_status` (`ACTIVE`), `users.token_version` (0), `audit_events`.
- **API:** `/api/auth/me` adds `role`, `account_status`, `capabilities`; JWT adds `ver` claim checked against DB.
- **Authorization:** policies used by every case/prediction route; registration cannot set a role.
- **Tests:** role-permission matrix tests for DOCTOR; disabled account → 401/403 on next request; token revocation; admin cannot be self-registered; audit rows for login, case create, case delete.
- **Acceptance:** existing tests pass; no change for current users.
- **Rollback:** downgrade drops columns; policies are pure functions behind the same behaviour.
- **Gates:** engineering; security owner review.

### Slice 4 — Doctor profile and verification (built with synthetic data; real use gated)

- **Objective:** `DoctorProfile`, `DoctorVerification` history, admin review queue.
- **Prerequisites:** Slice 3; D-02 (who verifies), D-07.
- **Backend:** `identity/doctor.py`, `identity/admin_router.py` (list/approve/reject/suspend with reason), policies requiring `APPROVED` for any patient-associated resource (none exist yet, so tests use synthetic fixtures).
- **Frontend:** doctor application form; verification status banner; minimal admin review screen (`/admin/verifications`).
- **DB:** `0005`: `doctor_profiles`, `doctor_verifications`. Legacy users: `NOT_SUBMITTED` (never auto-approved).
- **Tests:** state machine transitions; only admin decides; reasons recorded; credential change reopens verification (if D-07 approved).
- **Gates:** `PENDING_APPROVAL` for real verification operations (named verifier, D-02).

### Slice 5 — Patient profile, consent and CareLink (feature-flagged, synthetic only)

- **Objective:** The access backbone for any patient data.
- **Prerequisites:** Slice 4; D-04, D-08; N-05 (tenant).
- **Backend:** `registry/patients.py`, `registry/consent.py`, `care/links.py` (invite → accept/decline/cancel/expire → end/revoke), policies `can_access_patient(actor, patient, purpose)`.
- **Frontend:** patient invite acceptance, "my doctors" with revoke, doctor "my patients" list — only when `LIVERSIRA_PHASE2_REGISTRY` is on.
- **DB:** `0006`: `patient_profiles`, `consent_records`, `care_links` (token hash, expiry).
- **Tests:** cross-patient ID guessing → 404; revoked/ended/expired links deny immediately; unverified doctor cannot invite; consent withdrawal stops future access per policy.
- **Gates:** `PENDING_APPROVAL` (Phase 2 institutional/ethics/privacy approvals) for real patients.

### Slice 6 — Case review, release and patient-safe projections

- **Objective:** Physician review records, decisions, patient report revisions, and a patient API that cannot leak AI output.
- **Prerequisites:** Slices 1, 5; D-01, D-09.
- **Backend:** `cases/review.py` (`clinical_reviews`, `review_state` transitions), `cases/decisions.py`, `cases/patient_reports.py` (append-only revisions, publish action), `cases/patient_schemas.py` (allowlist), patient-associated case creation requiring verified doctor + active CareLink + consent.
- **Frontend:** review panel on `CaseReviewPage.tsx` (acknowledge flags, interpretation, next action, publish), patient "my examinations" view with neutral status and released reports only.
- **DB:** `0007`: `clinical_reviews`, `clinical_decisions`, `patient_reports`, `report_revisions`, `radiology_reports`; `cases.patient_id`, `cases.care_link_id` (nullable FKs).
- **Tests:** patient responses contain none of the AI contract field names; unreleased reports invisible to patients; corrections create revisions; publish blocked when AI failed unless a documented manual-review policy exists; private research cases never visible to patients.
- **Gates:** `PENDING_APPROVAL` for real patients; private research review works in MVP.

### Slice 7 — Coordinator operational workflow

Design and build only after D-06 approval; scoped assignments, status-only views, no clinical fields in coordinator schemas; tests that coordinators cannot approve, interpret, or publish. `PENDING_APPROVAL`.

### Slice 8 — Eligibility, registry enrollment, encounters, labs

`eligibility_reviews` (criteria version, rationale, reviewer), `registry_enrollments`, `encounters`, `lab_observations` (units, measured_at, nulls preserved). Criteria remain configuration with no default values until physicians approve (D-10). GES and any risk score: `estimate_not_available` unless the population criteria are recorded as met and approved. `PENDING_APPROVAL`.

### Slice 9 — Surveillance cycles and appointments

Deterministic, physician-approved protocol configuration only (no prediction); cycle and appointment state machines; OVERDUE as a workflow state, never an escalation. Disabled until D-10. `PENDING_APPROVAL`.

### Slice 10 — Notifications, audit/reporting hardening, production-readiness gates

Notification records with consent checks and no diagnosis content in messages; audit review screens (admin: metadata only); backup/restore and incident runbooks; monitoring; security assessment; object storage with short-lived signed URLs; encryption-at-rest decision; external validation evidence before any non-research AI use (D-11). Phase 3 items (risk scores, follow-up prediction) remain `NOT_AVAILABLE` until the scientific gate passes.

---

## 10. Migration and backward-compatibility strategy

### 10.1 Rules
1. Additive first: new tables and nullable columns (or columns with `server_default`); no rename or drop in the same release as the code that stops using them ("expand → migrate → contract").
2. Every migration has a working `downgrade` and is covered by the existing up/down/up test on SQLite and PostgreSQL (`tests/test_deploy.py:69-80`).
3. Data migrations copy, verify (hash/count), and only later delete; take a Neon branch before any contract migration (`DEPLOY.md`, "Changing the schema").
4. Keep the `migrate.py` baseline adoption untouched (`BASELINE_TABLES` describes `0001` only).
5. Never invent values for legacy rows (checksums, roles' verification, consent). Unknown stays null with a completeness marker.

### 10.2 Legacy accounts (RECOMMENDATION, needs N-06)
All existing users become `primary_role = DOCTOR`, `account_status = ACTIVE`, verification `NOT_SUBMITTED`. They keep full access to their own PRIVATE research cases (today's behaviour, consistent with D-05) and get no access to any patient-associated resource until verified.

### 10.3 Case and Prediction
- `cases`: expand as in §4.3; `content` stays the UI's source until the review UI reads new tables; parity test before contracting.
- `predictions`: writes disabled by flag in Slice 1; reads and deletes remain; after N-01, either export-and-drop or keep read-only. `patient_label` is never migrated into patient entities.

### 10.4 API compatibility
Additive response fields only within `/api/*`; breaking changes go to a new path or are announced with a deprecation header for one release. The SPA ships from the same image as the API, so SPA/API skew is limited to one deploy.

---

## 11. Test strategy and release gates

### 11.1 What was run during this audit

**No tests were run.** Running either suite requires installing the project's listed dependencies (`backend/requirements.txt` → LiverSira-AI with torch, transformers, etc.; `frontend/package.json` via `npm ci`). Installing what a project's files list needs the user's explicit approval in this environment, so the suites were not executed. Test results are therefore `UNKNOWN` here. CI on GitHub runs both suites on every push (`.github/workflows/ci.yml`); this audit did not query CI status.

### 11.2 Existing coverage (FACT)
- Backend: auth and passwords; token round-trip; production secret; upload size/type; 503/fail-closed; design cases C1–C6; flags; image checks (blur, colour, layout, documents); cross-user privacy for cases and predictions; migrations up/down on SQLite + PostgreSQL; baseline adoption; SPA serving and traversal; Space bundle contents and NLP freeze check.
- Frontend: auth page, new case page, case components (design test cases).
- Missing categories (constitution §13): role-permission matrix, care-link revocation, doctor verification, case state transitions, patient leak tests, AI adapter contract, E2E browser tests, frontend role routing.

### 11.3 Per-slice test additions
Listed in each slice (§9). Cross-cutting additions:
- `tests/policies/` — table-driven matrix tests generated from the baseline §3.2 matrix (allowed and denied actors per action).
- `tests/contracts/` — AI adapter contract tests; patient-schema leak test asserting no AI contract field names appear.
- E2E: Playwright smoke for the doctor research workflow (sign up → validate → analyse → review → history → delete) against the Docker image, extending `deploy/smoke_test.py`.

### 11.4 Release gates
| Gate | MVP-1 research demo | Phase 2 real patients |
|---|---|---|
| Engineering | Suites green; migrations tested; Slice 1–2 done | + policy matrix, audit, backups/restore drill, monitoring, security headers, rate limits, object storage |
| Clinical | Disclaimers, no scores, no Grad-CAM, flags shown (met today) | Physician-approved workflows, eligibility criteria, protocols; external CV validation (D-11) |
| Privacy / institutional | Synthetic/de-identified data only, enforced retention (Slice 2) | Ethics/IRB, Egyptian PDPL No. 151/2020 review, consent texts, DPA with hosts, encryption decision |

---

## 12. Open decision register

Baseline decisions D-01…D-12 keep their baseline wording and status; this audit adds what the code revealed.

| ID | Question | Why it matters | Options | Recommended default | Who approves | Proceed without it? |
|---|---|---|---|---|---|---|
| D-01 | Patient sees raw AI label after release? | Patient safety | No / yes | No (baseline) | Supervisor, clinical stakeholders | Yes — build allowlist with no AI fields |
| D-02 | Who verifies doctors | Slice 4 real use | Provisioned admin / named institutional verifier | Named verifier via admin role | Operational owner | Yes for code; no for real verification |
| D-03 | Patient self-upload | Phase 2 scope | Off / gated | Off for MVP-1 | Product owner, institution | Yes (stay off) |
| D-04 | Patient self-registration vs coordinator-created record | Slice 5 flow | Invite-claim / self-register | Invite-claim | Product owner | Partly (build invite-claim only) |
| D-05 | Keep private doctor research cases | Existing workflow | Keep / remove | Keep | Product owner | Yes |
| D-06 | Coordinator permissions | Slice 7 | Operational only / broader | Operational only | Product owner, clinicians | No for Slice 7 |
| D-07 | Re-verification on credential change | Slice 4 | Yes / no | Yes | Verification owner | Yes (implement as config) |
| D-08 | CareLink revocation and historical records | Retention | Policy options | Immediate access block; retention per policy | Legal / institution | Access block yes; retention no |
| D-09 | Report correction model | Slice 6 | Append revision | Append revision | Clinical | Yes |
| D-10 | Surveillance intervals / overdue threshold | Slice 9 | Configured values | None until approved | Physicians | No |
| D-11 | AI use with real patients | Gate | Off / on | Off until external validation | Clinical, institution | Yes (stay off) |
| D-12 | One primary role per account | Slice 3 | Single / multi-role | Single (ADR to revisit) | Tech lead | Yes |
| N-01 | Fate of legacy `/api/predictions` and its data | F-03 | Disable writes and keep reads / export then drop / keep | Disable writes now; drop after export window | Product owner | Yes (disable writes is reversible) |
| N-02 | Parser-v1.2 "lesion statement" in Case review | F-05, NLP routing rule | Move into LiverSira-AI with registered evaluation / keep labelled `RESEARCH_ONLY` / remove | Keep, label the source, and ask the AI owner to evaluate or own it | AI repository owner, supervisor | Yes (keep current behaviour) |
| N-03 | Public demo: open registration and data retention period | F-04 | Keep open with N-day retention / invite-only / closed | Invite-only or short retention (e.g. 7 days) on the public Space | Product owner, supervisor | Code yes; the value no |
| N-04 | Storage and encryption at rest | Phase 2 gate | Host-provided at-rest / app-level field encryption / object storage provider choice | Object storage with server-side encryption; document Neon guarantees | Security owner, institution | Yes for MVP (DB storage) |
| N-05 | Organization/hospital tenant (from the earlier design) | Data model shape for Phase 2 | Single-tenant / organization table now / later | Add `organization_id` only when a second institution is real; record in ADR | Product owner | Yes |
| N-06 | Legacy account policy | Slice 3 | §10.2 default / force re-registration | §10.2 default | Product owner | Yes |
| N-07 | Token storage | F-10 | `localStorage` + CSP / httpOnly cookie + CSRF | httpOnly cookie before Phase 2; CSP now | Security owner | Yes |
| N-08 | Modality/organ gate strength | F-07, F-15, constitution §5 | Keep warnings / promote some warnings to refusals / require a modality model | Server-side organ attestation now; AI owner to define refusal rules | AI owner, clinical | Partly |
| N-09 | AI package interface additions; runtime drift | F-02, F-08, F-13 | Expose filter version, span-mapping and colour helpers as public API; accept or reject torch 2.13 on the Space | Request public API; record runtime per inference meanwhile | AI repository owner | Yes |
| N-10 | Where scope/PRD documents live | RC-2 | Commit to `docs/product/` / link externally | Commit text or a stable link | Product owner | Yes |
| N-11 | NLP on ultrasound report text in the demo | F-16 | Keep with CT caveat / disable | Keep, `RESEARCH_ONLY`, caveat as today | AI owner, supervisor | Yes |
| N-12 | Burned-in identifiers in ultrasound frames | F-04 | Attestation only / crop header band / OCR check (needs evaluation) | Attestation + retention; no OCR claims | Privacy owner, AI owner | Yes |
| N-13 | Synchronous vs queued inference | Baseline §4.4B | Keep synchronous / add job queue | Keep synchronous for MVP; record attempt status | Tech lead | Yes |

---

## 13. Statement on changes

**No source code was changed during this audit.** No file under `backend/`, `frontend/`, `deploy/`, `ml/` or any configuration was edited, created, deleted, renamed, formatted or migrated. No commit, push, pull request or issue was made. No test suite or dependency installation was run, and no deployed system was contacted. The only files written are this report (`docs/architecture/PLATFORM_IMPLEMENTATION_AUDIT_AND_PLAN.md`, in a local, uncommitted clone) and its copy for download.

The optional documents (`ARCHITECTURE.md`, `DOMAIN_MODEL.md`, `ROLE_PERMISSION_MATRIX.md`, `STATE_MACHINES.md`) were **not** created: the repository has no `docs/architecture/` convention yet, and their content would duplicate the baseline. §2, §4, §7 and §9 of this report hold the implementation-specific parts; Slice 0 proposes creating them alongside the committed baseline.
