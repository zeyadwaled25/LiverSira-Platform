# Runbook: incident response

For the research demo (MVP-1) and the Phase 2 preview. Real-patient use needs the institution's own
incident process first (PENDING_APPROVAL).

## 1. Recognise

Examples: someone uploaded what looks like identifiable patient data; an account was used by someone
else; a model or check gives systematically wrong results; the Space leaks an error with internals;
a patient reports seeing something they should not.

## 2. Contain (minutes)

| Situation | Action |
|---|---|
| Identifiable data uploaded | Delete the case (owner) or have the admin suspend the account, then delete; check the audit trail for exports of it |
| Compromised account | Admin: **Suspend** (ends every session at once: `token_version`), then ask the owner to reset |
| Abuse through sign-up | `LIVERSIRA_REGISTRATION_OPEN=false` and restart |
| Phase 2 problem | `LIVERSIRA_PHASE2_REGISTRY=false` and restart: every Phase 2 route answers 404 at once |
| A model misbehaves | Remove its files or point `LIVERSIRA_ML_ROOT` at the previous release; the API answers 503 for it and keeps the rest |
| Leaked secret (`LIVERSIRA_JWT_SECRET`, database URL, HF token) | Rotate it in the Space and GitHub secrets; a new JWT secret signs everyone out |

## 3. Investigate

- Admin → **Audit trail**: filter by action (`auth.login`, `case.create`, `case.delete`,
  `account.export`, `patient.read`, `care_link.*`, `consent.*`, `patient_report.*`). Events hold
  ids, outcomes, a correlation ID and a salted client hash, never content.
- Match a user's report to server logs with the `X-Request-ID` they saw (it is in every response and
  stored with inference records).
- Inference records (`GET /api/cases/{id}/inferences`) show the exact model artifacts, runtime and AI
  commit that produced a result.

## 4. Recover and record

Restore data if needed ([backup-and-restore.md](backup-and-restore.md)), turn features back on one at
a time, and write a short note: what happened, when it was noticed, what was done, what changes
(code, settings or decisions) prevent it. Tell affected users when their data was involved.
