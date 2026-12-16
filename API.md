# Web API and web app

A FastAPI backend (`backend/src/liversira_api`) and a React web app (`frontend/`). Users sign up,
run the two frozen models, see each result explained, and find it again in their history.

**Research prototype, not for clinical use.** Every result carries the model card's caveats.

## Run locally

```bash
git clone --recurse-submodules https://github.com/zeyadwaled25/LiverSira-Platform.git
cd LiverSira-Platform
git -C ml lfs pull                           # the image model's checkpoints
cd backend && pip install -r requirements.txt   # LiverSira-AI from ../ml, then this API
uvicorn liversira_api.main:app --reload      # http://127.0.0.1:8000/docs

cd frontend && npm install && npm run dev    # http://localhost:5173 (forwards /api to :8000)
```

Each model loads the first time it is used. If its files are missing, its endpoint answers
**503** with the reason and everything else keeps working: the image model needs `git lfs pull`,
the report pipeline needs its gitignored model files copied into `ml/` and the ClinicalBERT base
checkpoint (see the NLP section of the LiverSira-AI README).

## Settings (environment variables)

| Variable | Default | |
|---|---|---|
| `LIVERSIRA_ENV` | `development` | `production` requires a JWT secret of 32+ characters |
| `LIVERSIRA_DATABASE_URL` | `sqlite:///./liversira.db` | PostgreSQL: `postgresql://user:pass@host/db` (install the `postgres` extra) |
| `LIVERSIRA_JWT_SECRET` | random per start | Without it, sign-ins end when the server restarts |
| `LIVERSIRA_TOKEN_MINUTES` | `720` | Token lifetime |
| `LIVERSIRA_REMEMBER_DAYS` | `30` | Token lifetime when a sign-in or sign-up sends `"remember": true` ("Remember me" in the mobile app); `0` turns it off. Signing out everywhere still ends it at once |
| `LIVERSIRA_CORS_ORIGINS` | `http://localhost:5173,…` | Comma-separated origins of the web app |
| `LIVERSIRA_MAX_UPLOAD_MB` | `10` | Largest image upload |
| `LIVERSIRA_MAX_REPORT_CHARS` | `20000` | Longest report text |
| `LIVERSIRA_NLP_DEVICE` | auto | `cpu` or `cuda` for ClinicalBERT |
| `LIVERSIRA_IMAGE_DEVICE` | auto | `cpu` or `cuda` for the image model (the Hugging Face Space uses `cpu`) |
| `LIVERSIRA_ML_ROOT` | `ml/` | A LiverSira-AI checkout: frozen code and model files |
| `LIVERSIRA_STATIC_DIR` | unset | The built web app (`frontend/dist`). When set, the API serves it too, on the same origin (the Docker image does this) |
| `LIVERSIRA_LEGACY_PREDICTIONS_ENABLED` | `false` | Turns the retired `POST /api/predictions/*` writes back on (they skip the image checks; audit F-03) |
| `LIVERSIRA_DEMO_RETENTION_DAYS` | `0` | Research-demo retention: new cases are deleted this many days after they were made (hourly, and by `python -m liversira_api.retention`). `0` keeps them |
| `LIVERSIRA_REGISTRATION_OPEN` | `true` | `false` closes sign-up (403); existing accounts still sign in |
| `LIVERSIRA_DOCS_ENABLED` | off in production | `/docs`, `/redoc` and `/openapi.json` (on in development) |
| `LIVERSIRA_AUTH_RATE_LIMIT_PER_MINUTE` | `10` | Sign-in and sign-up attempts per client address per minute, and sign-in attempts per e-mail per minute (429 above); `0` turns it off |
| `LIVERSIRA_GOOGLE_CLIENT_ID` | unset | Google sign-in: the OAuth client ID (type *Web application*). With the secret below, the apps show "Continue with Google" ([DEPLOY.md](DEPLOY.md#google-sign-in)) |
| `LIVERSIRA_GOOGLE_CLIENT_SECRET` | unset | Google sign-in: that client's secret. A Space **secret**, never a variable |
| `LIVERSIRA_PUBLIC_URL` | read from each request | The server's public address, for the Google redirect URI (`<url>/api/auth/google/callback`). Only needed when the proxy does not pass the right host |
| `LIVERSIRA_GOOGLE_RETURN_SCHEMES` | `liversira` | App link schemes a Google sign-in may return to, besides this server and the CORS origins (`exp` is added outside production for Expo Go) |
| `LIVERSIRA_REVERIFY_ON_CREDENTIAL_CHANGE` | `true` | An approved doctor who changes licence or specialty goes back to PENDING (decision D-07) |
| `LIVERSIRA_PHASE2_REGISTRY` | on in `development`, **off in `production`** | Patients, patient sign-up, doctor-patient links, consent and patient reports. Off: every route answers 404 and the web app hides them. A demo deployment turns it on explicitly with `true`. Test patients only: PENDING_APPROVAL for real use |
| `LIVERSIRA_FORWARDED_ALLOW_IPS` | `*` | Container and Space only: the proxy addresses whose `X-Forwarded-For` is trusted (audit F-21). Set it where the proxy's address is known |
| `LIVERSIRA_LATENCY_WINDOW` | `1000` | Response times on the admin's monitoring page: the newest N requests per route are kept in memory for p50/p95/p99. `0` turns the timing off |
| `LIVERSIRA_ANALYSIS_WORKERS` | `1` | Cases analysed at the same time in the background (`Prefer: respond-async`, below). Each worker runs both models, so raise it only with spare CPU and memory |
| `LIVERSIRA_ANALYSIS_QUEUE` | `8` | Background analyses waiting for a worker, per process. Above it `POST /api/cases` answers 503 with `Retry-After: 10`; `0` turns background analysis off (every upload waits for its result, as before) |
| `LIVERSIRA_ANALYSIS_TIMEOUT_SECONDS` | `600` | A job still pending after this long (the server restarted while it ran) is reported as failed, 503, so the app can ask for a new upload |
| `LIVERSIRA_TRACING` | `false` | OpenTelemetry traces (request, SQL statement and model spans) with no patient data: see [DEPLOY.md](DEPLOY.md#tracing-optional). Off: the SDK is not even loaded |
| `LIVERSIRA_TRACING_EXPORTER` | `otlp` | `otlp` (to `OTEL_EXPORTER_OTLP_ENDPOINT`, with `OTEL_EXPORTER_OTLP_HEADERS`) or `console` (the server log) |
| `LIVERSIRA_TRACING_SAMPLE_RATIO` | `0.1` | Share of traces kept, 0 to 1 |
| `LIVERSIRA_CACHE` | `off` | `memory` keeps the admin's monitoring aggregates in this process for a short time ([DEPLOY.md](DEPLOY.md#cache-optional)). Nothing about a patient, a case or a user is ever cached |
| `REDIS_URL` | unset | A Redis shared by several instances (`redis://host:6379/0`): the sign-in rate limit, the used Google sign-in tickets and the cache are then shared ([DEPLOY.md](DEPLOY.md#several-instances-optional)); needs the `redis` extra. Unreachable at start: logged, no cache, and the limits stay per process |
| `LIVERSIRA_CACHE_TTL_SECONDS` | `60` | How long a cached value is kept (each one 10 % more or less, so they do not all expire together) |
| `LIVERSIRA_CACHE_MAX_ITEMS` | `256` | `memory` only: values kept, least recently used dropped first |
| `ASSET_BASE_URL` | unset | Build **and** run time: the web app's hashed JS, CSS and fonts load from this address, such as a CDN ([DEPLOY.md](DEPLOY.md#static-files-on-a-cdn-optional)). The API, `index.html` and case images never do |
| `LIVERSIRA_AI_COMMIT` | unset | The LiverSira-AI commit, recorded with each inference when `ml/` has neither `.git` nor an `AI_COMMIT` file |

The web app reads `VITE_API_URL` at build time when the API is on another origin.
Tables are created at start-up (`create_all`) for development and tests. Deployed databases are
managed with Alembic migrations (`backend/migrations`, `alembic upgrade head`): see [DEPLOY.md](DEPLOY.md).

## Endpoints

Interactive docs at `/docs` (use **Authorize** to sign in). All `/api/cases` and `/api/predictions`
routes need `Authorization: Bearer <token>`, and each user sees only their own cases and predictions.

| Method | Path | |
|---|---|---|
| POST | `/api/auth/register` | `{email, full_name, password, role?}` → token. `role`: `DOCTOR` (default) or `PATIENT` (needs Phase 2; creates the patient record). Password: 8+ characters with a letter and a digit. 409 if the e-mail exists |
| POST | `/api/auth/login` | `{email, password, role?, remember?}` → token (with `remember`, it lasts `LIVERSIRA_REMEMBER_DAYS`). 401 on a wrong e-mail or password (same answer for both). An account made with Google that has no password gets 401 `{detail: {code: "use_google"}}`. With `role` (`DOCTOR`, `PATIENT`, `SYSTEM_ADMIN`: the sign-in screen's tabs), an account of another type gets 403 `{detail: {code: "wrong_role", role, message}}`, checked after the password |
| GET | `/api/auth/config` | No sign-in needed: `{google, registration_open, patient_signup, remember_days}`, what the sign-in screens may offer |
| GET | `/api/auth/google/start` | Opened in a browser: `return_to` (a path on this server, a CORS origin, or `liversira://…`), `challenge` (base64url SHA-256 of the app's verifier), `role` (`DOCTOR`/`PATIENT`), `remember`. Goes to Google, then back to `return_to` with `ticket` (or `error`: `cancelled`, `wrong_role` + `role`, `suspended`, `email_unverified`, `signup_closed`, `patients_off`, `admin_password`, `google_off`, `expired`). After `#` for a web page, as a query for an app link |
| POST | `/api/auth/google/exchange` | `{ticket, verifier}` → token. The ticket lasts 2 minutes, works once, and only with the verifier that started the sign-in. A Google account signs in to the account it is linked to, else to the account with its (Google-verified) e-mail, which it then links; else a new account of `role` is made (no password). Administrators keep to their password |
| POST | `/api/auth/password` | `{current_password?, new_password, remember?}` → a new token. Changes the password (the current one is required when the account has one) or sets the first one of a Google account. Every other session ends |
| GET | `/api/dashboard` | DOCTOR: counts (cases, this week, to check first (`cases_flagged`), not-reviewed cases with a critical flag (`cases_critical`), waiting for review, linked patients, unanswered requests), the verification status, the 6 newest cases, and `review_first`: up to 5 not-reviewed cases in the review order (below) |
| POST | `/api/auth/token` | The same sign-in as a form, for `/docs` |
| GET | `/api/auth/me` | The signed-in user with `role`, `account_status`, `verification_status`, `capabilities` and the server's `features` |
| POST | `/api/auth/logout` | Sign out everywhere: every token of the account stops working |
| GET | `/api/capabilities` | The server's feature flags and the signed-in actor's capabilities |
| GET | `/api/admin/users` | SYSTEM_ADMIN: accounts (metadata only): `q`, `role`, `account_status`, `limit`, `offset` |
| POST | `/api/admin/users/{id}/status` | SYSTEM_ADMIN: `{status: ACTIVE\|SUSPENDED\|DISABLED, reason}`. Suspending ends the account's sessions; an admin cannot change their own |
| GET | `/api/doctor/profile` | DOCTOR: the professional profile, verification status and history (NOT_SUBMITTED when there is none) |
| PUT | `/api/doctor/profile` | DOCTOR: `{license_number, license_authority, specialty, institution?, country?}`. An APPROVED doctor who changes licence or specialty goes back to PENDING (`LIVERSIRA_REVERIFY_ON_CREDENTIAL_CHANGE`) |
| POST | `/api/doctor/profile/submit` | DOCTOR: ask for verification (NOT_SUBMITTED, REJECTED or REVOKED → PENDING) |
| GET | `/api/admin/verifications` | SYSTEM_ADMIN: profiles by `status` (default PENDING) |
| POST | `/api/admin/verifications/{user_id}/decision` | SYSTEM_ADMIN: `{decision: approve\|reject\|revoke, reason}`; never about their own account |
| POST | `/api/patients` | Phase 2, verified DOCTOR: `{display_name, birth_year?, sex?, synthetic: true}` → the patient and a one-time `invite_token` (7 days) |
| GET | `/api/patients` | Phase 2, DOCTOR: their patients with the newest care link, the consent and whether `access` is open now |
| POST | `/api/patients/link` | Phase 2, verified DOCTOR: `{email}` of a PATIENT account → an INVITED link the patient answers in the app (404: no patient account; 409: already linked or waiting) |
| GET | `/api/patients/{id}` | Phase 2: one patient, only through an ACTIVE link with GRANTED consent (else 404, audited) |
| POST | `/api/patients/{id}/invitation` | Phase 2: a new invitation when the last link is no longer INVITED or ACTIVE |
| POST | `/api/care-links/{id}/cancel` · `/end` | Phase 2, the doctor: withdraw an invitation, or end care (`{reason?}`) |
| POST | `/api/care/invitations/preview` · `/claim` · `/decline` | Phase 2, no sign-in (the token is the credential, rate limited): see the invitation; create the PATIENT account with consent; decline |
| POST | `/api/care/invitations/accept` | Phase 2, a signed-in PATIENT accepts a new invitation to their own record |
| GET | `/api/me/patient` | Phase 2, PATIENT: their own record (`public_ref`, name, birth year, sex) |
| POST | `/api/me/care-links/{id}/accept` · `/decline` | Phase 2, PATIENT: answer a doctor's request; accepting needs `{consent: true, consent_version}` and records the consent |
| GET | `/api/me/care-links` · POST `/api/me/care-links/{id}/revoke` | Phase 2, PATIENT: their doctors; remove a doctor's access |
| GET · POST | `/api/me/consents` | Phase 2, PATIENT: consent history; grant or withdraw (`{status, version}`), a new row each time |
| GET | `/api/cases/{id}/review` | The case's reviews, decisions, patient report and `publish_blockers` (the case's doctor; a patient's case needs care access; another doctor linked to the patient may read it) |
| POST | `/api/cases/{id}/reviews` | `{acknowledged_flags, interpretation, next_action}`: a new review (append-only). Works on private research cases too |
| POST | `/api/cases/{id}/decisions` | `{kind: MANUAL_REVIEW\|NO_FURTHER_ACTION\|FOLLOW_UP\|REFER, rationale}` (append-only) |
| POST | `/api/cases/{id}/patient-report/revisions` | Phase 2, a patient's case: `{body, reason?}`, a new revision each time; a correction after publishing needs `reason` |
| POST | `/api/cases/{id}/patient-report/publish` | Phase 2: release the newest revision. 409 with `blockers` without a review acknowledging every flag, or without a usable image result and no MANUAL_REVIEW decision |
| GET | `/api/me/examinations` · `/api/me/examinations/{id}` | Phase 2, PATIENT: their examinations with a neutral status, and the published report only (an allowlist: never AI output) |
| GET | `/api/admin/audit` | SYSTEM_ADMIN: the audit trail, newest first: `action`, `actor_user_id`, `target_type`, `target_id` |
| GET | `/api/admin/monitoring` | SYSTEM_ADMIN: model monitoring, aggregates only (no report text, image, case, patient or user id): the report pipeline's measures beside the Validation baseline (`ml/results/nlp/phase10/monitor_validation.json`), the liver-text filter's drops, the image model's runs and the review order. `days` limits it to the last N days. See [Model monitoring](#model-monitoring) |
| GET | `/api/auth/me/export` | A zip of the user's own data: account, cases (review content, report, inference records, image) and legacy predictions |
| DELETE | `/api/auth/me` | `{password}` → 204. Deletes the account with all its cases, images, reports, records and predictions. 401 on a wrong password |
| GET | `/api/models` | The two models, whether each is loaded or unavailable, and their versions (`version`, `version_label`, `release` for the report model, `validation_status`), read from the AI package's frozen files. The reason a model is unavailable is only in the server log |
| POST | `/api/cases` | Multipart `image` (JPG or PNG), `liver_confirmed` (must be `true`: no model checks the organ, 422 otherwise), `deidentified_confirmed` (must be `true`: the data is synthetic or de-identified, recorded as `data_attestation`), optional `report_text`, `same_exam` (bool). Runs both models, builds the Case review content and saves the case with its image and one immutable inference record per model run (`inferences`). 413 too large, 415 not a JPG/PNG, 503 image model missing. A missing report model does not fail the case: its `report.status` is `unavailable` |
| GET | `/api/cases/jobs/{job_id}` | A background analysis (see [Background analysis](#background-analysis)): `{id, status: pending\|done\|failed, case_id, error_status, error_detail, created_at, finished_at}`. Only the user who uploaded the case; 404 for anyone else |
| GET | `/api/cases/{id}/inferences` | The case's inference records with their provenance: artifact checksums, calibration and preprocessing versions, the pipeline's own `versions`, the liver-text filter the Platform ran (`upstream_preprocessing`), the input's SHA-256 and checks, the runtime (torch, device), the AI commit and the request's correlation ID |
| POST | `/api/cases/validate` | Multipart `image`. Checks the image before analysis and stores nothing (see *Image checks*) |
| GET | `/api/cases` | The user's cases, newest first, or with `sort=priority` in the review order (below): `flagged` (true: a review flag, or a count above 0 from C3 with no flag; false: neither), `review` (`pending`: waiting for review, as the dashboard counts it; `done`: reviewed), `days` (the last N days), `patient_id` (a linked patient's whole history, including cases other linked doctors filed, when the consent is v2 or later), `q` (image file name), `limit`, `offset`, or `cursor`: the page's `next_cursor` (null on the last page), with the same filters and sort. A cursor keeps its place when cases are added or deleted between pages and costs the same on every page (on 5,000 cases, the page at 4,000: 4.5 ms with offset, 0.09 ms with the cursor); offset keeps working. Each case has `review_priority` |
| GET | `/api/cases/{id}` | One case, as `POST` returned it, with `doctor_user_id` and `doctor_name` (who filed it). A linked patient's case filed by another doctor is readable (audited as `case.view_shared`) when the patient's consent is v2 or later; only the filing doctor reviews, changes or deletes it |
| GET | `/api/cases/{id}/image` | The case's stored image: re-encoded without metadata (EXIF, text chunks), orientation applied. Cases saved before migration 0003: as uploaded |
| DELETE | `/api/cases/{id}` | Delete the case with its image and report |
| POST | `/api/predictions/image` | **Retired** (410) unless `LIVERSIRA_LEGACY_PREDICTIONS_ENABLED`: use `/api/cases`. Multipart `file` and optional `patient_label`; skips the image checks |
| POST | `/api/predictions/report` | **Retired** (410) unless enabled. `{text, patient_label?}` |
| GET | `/api/predictions` | History, newest first: `kind`, `q` (label search), `limit`, `offset` |
| GET | `/api/predictions/{id}` | One result with the model's full output |
| DELETE | `/api/predictions/{id}` | Delete one result |
| GET | `/api/health` | Liveness |
| GET | `/healthz` | Liveness for a load balancer: the process answers (nothing else checked) |
| GET | `/readyz` | Readiness: 200 when the database answers and both models are loaded, else 503 with each check's state; the first call starts loading the models in the background |

Every response carries an `X-Request-ID` header (the caller's own, when it is a plain token of 8–64
letters, digits, `.`, `_` or `-`); the same ID is stored with the inference records it created.

## Roles, sessions and the audit trail (audit Slice 3)

Every account has one primary role: `DOCTOR` (sign-up), `PATIENT` (by a doctor's invitation, Phase 2),
`COORDINATOR` (not available until decision D-06) or `SYSTEM_ADMIN`, which is never registrable and
is provisioned with `python -m liversira_api.identity.provision_admin --email … --name …` (password
from `LIVERSIRA_ADMIN_PASSWORD` or asked). Accounts made before migration 0004 are active doctors
with their private research cases (decision N-06).

Tokens carry the user id, issuer, audience, a `jti` and `ver`, never a role. The role and status are
read from the database on every request; `ver` must equal the account's `token_version`, which sign-out
everywhere and a suspension bump. Every route asks a deny-by-default policy (`policies/`) and answers a
non-disclosing 404 for records the caller may not see. Sign-in and sign-up are rate limited.

`audit_events` is append-only (the ORM refuses updates and deletes): sign-up, sign-in (including
failures and rate-limit refusals), sign-out, case creation and deletion, exports, account deletion,
retention deletions and every admin and verification decision, with the request's correlation ID and a
salted hash of the client address. It never holds report text, images, names or model outputs.
Responses carry a Content-Security-Policy (frames only from Hugging Face), `nosniff`, `no-referrer`
and, in production, HSTS.

## Doctor verification (audit Slice 4)

`doctor_profiles` holds the licence, issuer, specialty and institution with the current status;
`doctor_verifications` is the append-only history (who, when, why, and a snapshot of the details).
The state machine is in `identity/doctor.py`: NOT_SUBMITTED → PENDING → APPROVED or REJECTED;
APPROVED → REVOKED, or back to PENDING on a credential change; REJECTED and REVOKED can be resubmitted.
Unverified doctors keep their private research cases; anything about a patient needs APPROVED. Accounts
made before Slice 4 are NOT_SUBMITTED. Verifying real doctors waits for decision D-02 (who verifies).

## Patients, care links and consent (audit Slice 5, Phase 2)

On by default in development only; production keeps it off unless `LIVERSIRA_PHASE2_REGISTRY=true`
is set (the graduation demo sets it), and every route then answers 404. Test patients only: using it with real patients is PENDING_APPROVAL (decisions D-01, D-04). A patient joins
in one of two ways: a doctor's one-time invitation link, or their own sign-up as a patient followed by
a doctor's link request by e-mail (`POST /api/patients/link`), which the patient accepts with consent.
The e-mail only finds the account: the request is an INVITED link like an invitation (verified doctor
only, rate limited, expires after 7 days, no access before the patient accepts with consent). It keeps
no token, because the patient answers signed in to their own account. A patient case belongs to the
doctor who filed it: another doctor linked to the same patient never sees it, and ending or revoking a
link stops access at once. `patient_profiles` hold a
pseudonymous `public_ref` and minimal fields; the AI never receives them. A verified doctor invites;
the invitation token is shown once and stored as a SHA-256. `care_links` move INVITED → ACTIVE |
DECLINED | CANCELLED | EXPIRED (lazily, when read) and ACTIVE → ENDED (doctor) | REVOKED (patient).
`consent_records` are append-only and versioned (`v1-draft` until the consent text is approved); the
newest `care_link_access` row decides. A doctor sees a patient only with an ACTIVE link of their own,
GRANTED consent and an APPROVED verification (`policies/patients.py`); anything else is a 404 at once.

## Review and patient reports (audit Slice 6)

`clinical_reviews` and `clinical_decisions` are append-only; a review moves the case's `review_state`
from NOT_STARTED to REVIEWED, publishing to RELEASED. `POST /api/cases` takes an optional `patient_id`
(Phase 2): the case is then a patient's examination (`case_type` patient, `visibility_state` CARE_TEAM,
never deleted by the demo retention nor by its doctor) and its doctor sees it only while the care link
and consent are open. `patient_reports` hold the status and the published revision; `report_revisions`
are append-only (decision D-09). Patients read `/api/me/examinations`, built from an allowlist
(`PatientExamination`): a test checks that no AI field name or result ever appears in a patient answer.

### The review order

Each case gets a `review_priority` when it is saved (migration 0010 fills it for older cases), the same
order as the AI's review queue (LiverSira-AI `scripts/nlp/monitor.py --queue`, Amendment 10 section 6):

1. a **critical** pipeline flag (`presence_count_conflict`, `empty_liver_text`, ...);
2. a **review** flag: a pipeline flag of severity review, or the Platform's image-report cross-check;
3. a count **above 0 that C3 gave with no flag**: C3 estimated it (no sentence states the number), and
   no flag would bring it to a doctor otherwise.

`null`: nothing to check first. Info flags never raise a case. `flagged=true` means priority 1-3 (before
this, only cases with a flag counted, so a C3 count never reached a doctor).

## The patient's whole record (Phase 2)

What a doctor of the care team sees and records about a linked patient, beyond the examinations.
Same gate as the patient routes (Phase 2 flag, verified doctor, ACTIVE care link, GRANTED consent;
a 404 otherwise), and the same shared-history rule as the cases: on consent v2 every linked doctor sees
everything the care team recorded; on an older consent, only what they recorded themselves.

| Endpoint | What |
|---|---|
| `GET /api/lab-tests` | The lab tests the record takes (liver panel, blood count, kidney, AFP), with units and the typical adult range used for the low/high marks |
| `GET /api/patients/{id}/record` | Medical history (procedures, medicines, conditions, allergies), lab results (newest first) and a timeline of everything dated, examinations included |
| `POST /api/patients/{id}/history` | Add a procedure (microwave ablation, RFA, TACE, resection...), a medicine, a condition or an allergy |
| `POST /api/patients/{id}/history/{entry}/stop` | A medicine stopped or a condition ended on a date (any linked doctor) |
| `POST /api/patients/{id}/history/{entry}/remove` | Remove a wrong entry, with a reason (only who recorded it; the row is kept) |
| `POST /api/patients/{id}/labs` | One day's lab results: `{taken_on, results: {code: value}, note}` |
| `POST /api/patients/{id}/labs/{lab}/remove` | Remove a wrong result, with a reason (only who recorded it; the row is kept) |
| `GET /api/patients/{id}/compare/labs?previous=&current=` | Two lab results side by side (default: the two newest): each value, its change, low/normal/high, and the trend (improved, worsened, stable, changed, new, missing) |
| `GET /api/patients/{id}/compare/imaging?previous=&current=` | Two examinations side by side (default: the two newest): what the image model, the report reader and the doctor's review recorded, and what changed. The images come from `/api/cases/{id}/image`; nothing measures the lesion |
| `GET /api/patients/{id}/summary` | The whole status on one screen: latest examination and its change, latest labs with the values out of range and their change, medicines taken now, procedures, conditions, allergies, and points to check as codes (`attention`) |

The summary and comparisons restate what was recorded: they do not diagnose and compute no risk score.
Reads and writes are audited with ids only (`patient.record_read`, `patient.history_add`,
`patient.labs_add`, `patient.summary_read`, ...). A patient's data export includes their record
(`medical_record.json`). Tables: `medical_history_entries` and `lab_results` (migration `0009`).

## Inference records (audit Slice 1)

`liversira_api/ai/adapter.py` is the only module that imports `liversira_ai`. Each model run on a
case is one insert-only row in `ai_inferences` (the ORM refuses an update), with `status` one of
`succeeded`, `rejected_input`, `failed`, `not_ready`, `abstained`, the AI package's output verbatim,
and the provenance read from its frozen files (`ai/registry.py`): checkpoint hashes and thresholds
from `calibration.json`, preprocessing from `config.yaml`, and the Phase 8 freeze hashes for the
report pipeline. `provenance_completeness` is `complete`, `partial` (a field was missing), or
`legacy_partial` for cases saved before migration 0002, which are backfilled from their stored
content with null checksums (never invented). `model_versions` lists every version served, all
`RESEARCH_ONLY`.

## Model monitoring

`GET /api/admin/monitoring` (the admin's **Model monitoring** tab) counts what the models gave on this
server. It reads the stored inference records and never returns one.

- **Report reader:** the measures of LiverSira-AI's `scripts/nlp/monitor.py` (same names, same
  counting; a test checks them against the script on its 20 fixed records), each beside its rate on
  Validation (1,389 CT reports, `monitor_validation.json`). The ones to watch first, from the NLP model
  card: `flag presence_count_conflict`, `count_from_c3_above_0`, `empty_input`, and
  `not_ready_field_with_value` (must stay 0). More than one version line is a warning.
- **Liver-text filter:** the Platform runs the frozen filter on the full report before the pipeline.
  Since this change each NLP record stores what it kept, as numbers only
  (`upstream_preprocessing.liver_text_filter.run`: characters in and kept, sentences dropped, whether
  no liver text was left). `dropped_lesion_sentences` counts dropped sentences that name a lesion
  (parser v1.2's lesion words) and no organ other than the liver (the filter's own `organs_in`): the
  known losses of Amendment 10, section 4.1 look like that. It is a signal, not a verdict. Records saved
  before have no counts (`not_measured`).
- **Image model:** runs by status (classified, refused, failed) and decision.
- **Review order:** cases by `review_priority`.
- **Response times** (`latency`): per route template (`GET /api/cases/{case_id}`, never a real id,
  query or body), the requests since this process started, and p50, p95, p99 and max in milliseconds
  over the newest `LIVERSIRA_LATENCY_WINDOW` requests of each route, with the count of 5xx answers.
  In memory, per process: a restart starts again, and each instance counts its own. `days` does not
  apply to it.

## What is explained, and what is not

- **Image:** the calibrated P(HCC), the 0.362 threshold, a plain-language reading, and the
  caveats (two classes only, reliance on the image frame, no external test). Images with many
  colored pixels (Doppler, CEUS) are rejected without a class.
- **Report:** presence (P1 score, not calibrated), count with its reason, the parser's evidence
  highlighted in the original report, review flags, and the fields that are not ready.
- **No Grad-CAM:** its mass falls on the edges of the ultrasound fan, not on the lesion
  ([model card](ml/docs/cv/model_card.md)), so it would suggest an explanation the model does not have.

## Cases (what the web app uses)

A case is one B-mode image plus, optionally, the report from the same examination (MVP-1 UI design,
phase 5). `cases.build_case` turns the two model outputs into what Case review shows, and adds
nothing the models did not say, except the image-report cross-check:

- **Image:** `label` is `HCC-like` or `hemangioma-like`, with no score (the model card: scores sit
  near 0 or 1 and do not show how sure a doctor should be). CEUS/Doppler images are `rejected`.
- **Lesion mentioned:** `stated_absent` (the report says there is no lesion, with the sentence),
  `unclear`, `not_mentioned`, or `inferred` (P1's Yes/No from the whole report). The first three
  come from parser v1.2's own presence decision, now returned as `lesion_statement` in the report
  output, because P1 cannot tell "no lesion" from "not mentioned".
- **Number of lesions:** a number with the sentence it came from, `estimated` (C3), `not_stated`
  ("multiple" with no number: C3's guess is not shown) or `not_shown` (no system gave one).
- **Flags:** the pipeline's review flags in plain words (`presence_count_conflict`,
  `count_abstained`, `unquantified_count_from_c3`, `empty_liver_text`, `truncated_input`), each
  linked to its field. Only when `same_exam` is true and the image was classified: a flag when the
  report says there is no lesion, and a note when it does not mention one.

## Background analysis

`POST /api/cases` runs both models before it answers, which takes seconds. A client that sends
`Prefer: respond-async` ([RFC 7240](https://www.rfc-editor.org/rfc/rfc7240)) gets an answer as soon as
the upload is checked:

1. Everything that can be refused without the models is still answered at once, as before: 401, 413,
   415, 422 (the confirmations, the image checks, the report length).
2. Otherwise `202 Accepted` with the job (`status: pending`), `Location: /api/cases/jobs/<id>` and
   `Preference-Applied: respond-async`. 503 with `Retry-After: 10` when `LIVERSIRA_ANALYSIS_QUEUE`
   jobs are already waiting. With `LIVERSIRA_ANALYSIS_QUEUE=0` the header is ignored: `201` with the
   case, analysed in the request, as without it.
3. A worker thread in the same process runs the same code as the synchronous request: the same
   models, the same case, the same inference records and the same audit entries, with the request's
   correlation ID and client address. The case and the job's `done` are saved in one transaction.
4. The client polls `GET /api/cases/jobs/<id>` until `done` (then reads `GET /api/cases/<case_id>`)
   or `failed`: `error_status` and `error_detail` are what the synchronous request would have
   answered (for example 503 when the image model is missing). An unexpected error is `500` with
   `Internal server error`; its type is in the server log, never its message.

Without the header nothing changes: `201` with the case. The web app sends it; the phone app does
not yet, so the versions already installed keep working. A job keeps no patient data (ids, status,
times and the error's text only) and is deleted a day after it finished, or with the account. The
worker's time per case is on the monitoring page as `POST /api/cases (background analysis)`.

## Image checks

`POST /api/cases/validate` returns `{ok, checks, width, height, format}`; `POST /api/cases` runs the
same checks and answers 422 if one fails, so a refused image never reaches the model. Each check
has `status` (`pass`, `warn`, `fail`) and `heuristic` (true when it is an estimate).

| Check | Can refuse? | How |
|---|---|---|
| `file` | yes | A readable JPG or PNG |
| `resolution` | yes, under 128 px | Warns under 224 px (the model's input size) |
| `colour` | yes | The image model's own rule: more than 0.5% of pixels with channel spread ≥ 60 is Doppler or colour CEUS |
| `sharpness` | yes, when very blurred (heuristic) | Variance of the Laplacian on the 512 px grey image: the lower of the whole image's and the tissue's alone, with overlay text and calipers clipped. Refused under 12, warned under 25 |
| `exposure` | no (heuristic) | Brightness and contrast of the imaged area |
| `layout` | yes, for photos and documents (heuristic) | B-mode tissue is speckled everywhere: large smooth bright areas (over 8% of the image) or white areas (over 12%) are refused. No scan background in the corners (zoomed or cropped) and side-by-side panels only warn. It cannot reliably tell ultrasound from CT or MRI |
| `liver` | no (heuristic) | Automatic: no model checks the organ, so it follows `layout`: `pass` for a frame that looks like a whole B-mode scan, `warn` otherwise. `liver_confirmed=false` still refuses the case; nothing has to be ticked |

`POST /api/cases` removes identifiers from the **report text** automatically, before any model reads
it and before it is stored (`deidentify.py`, `deid_rules_v2`, English and Arabic): labelled fields
(`Name:`, `MRN:`, `DOB:`, `الاسم:`, `الرقم القومي:`, `تاريخ الميلاد:`...), dates (numeric or with
month names, Western or Arabic-Indic digits), numbers of 7+ digits, phone numbers (international and
Egyptian mobiles), e-mails and names after a title (`Mr.`, `Dr.`, `السيد`, `د.`) become `[NAME]`,
`[DATE]`, `[ID]`... Measurements, segments, scores, lab values and years on their own are kept
(`tests/test_deidentify.py`). A name in free text with no label or title is **not** recognised.

Three kinds of identifiers, three answers:

| Where | What happens |
|---|---|
| Report text | Removed by the rules above (a filter: it lowers the risk, it does not prove nothing is left) |
| Image metadata (EXIF, PNG text) | Removed from the stored copy (`storage.strip_metadata`) |
| Text burned into the image pixels | **Not removed and not checked.** `deidentification.image_burned_in_text` is always `not_checked`, and the web app says so before and after analysis |

`data_attestation` is `report_rules_only:deid_rules_v2`: it records what was done, and never says the
image is de-identified (an API client that sends `deidentified_confirmed=true` records
`synthetic_or_deidentified:v1`, its own statement).

**Same examination.** `same_exam` is the uploader's statement (the web app sends `true` when a report
is added with the image, unless the doctor says otherwise), stored as `same_exam_basis:
{source: "uploader_statement", verified_by_system: false}`. The system does not check that the
image and report come from the same patient or visit, nor the organ or modality of the report. What
"comparison" means is only a consistency check between two model outputs: whether the report reader
found a lesion (and how many) against the image label, raising a review flag when they disagree.

The heuristic thresholds were tuned on the 5,385 SMC-LUD frames: 1 B-mode frame is refused by
them and 1.3% get a warning, while 89% of frames blurred by 2 px and every frame blurred by 3 px
are refused. [docs/image-checks-calibration.md](docs/image-checks-calibration.md) has the numbers,
and `backend/scripts/calibrate_image_checks.py` measures them again.

## Stored data

`users` (e-mail, name, bcrypt hash); `cases` (the image file and its name, type and SHA-256, the
report text, the same-examination answer, a summary for the history list, and the Case review
content with both model outputs as JSON); and `predictions` (kind, label, summary, score, review
flag, the model output as JSON, the report text or the image's file name and SHA-256: images sent
to `/api/predictions/image` are not stored). Images are in `image_assets` (`storage/`, database
backend), without metadata; the hash of the upload the model read is kept as `original_sha256`.
Burned-in text in the pixels is not removed, which is why each upload needs the de-identification
confirmation. Deleting a case deletes its image and records; `DELETE /api/auth/me` deletes an
account with everything in it, and `GET /api/auth/me/export` downloads it first. With
`LIVERSIRA_DEMO_RETENTION_DAYS` set, cases are also deleted when they expire.
The New case screen asks users not to include names or patient IDs.

## Tests

```bash
cd backend && pytest             # fake models: auth, validation, history, errors
cd frontend && npm test           # result components
```
