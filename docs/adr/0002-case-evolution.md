# ADR 0002 — Evolve `cases` additively and keep AI outputs in their own immutable table

- Status: accepted (Slice 0); implemented in Slices 1, 2 and 6
- Context: audit §4.3 and §10. `cases.content` is a mutable JSON document that mixes AI outputs with
  presentation text; the image bytes live in `cases.image_data`; `predictions` duplicates the AI
  outputs with a free-text `patient_label`.

## Decision

1. `cases` stays the Case aggregate root. New columns are nullable or have a server default:
   `liver_confirmed`, `visibility_state` (`PRIVATE`), `case_type` (`research`), `review_state`
   (`NOT_STARTED`), `updated_at`, then `data_attestation`, `expires_at`, `patient_id`, `care_link_id`.
2. Every model run is one insert-only row in `ai_inferences` with its provenance. Legacy cases are
   backfilled from `content` with `provenance_completeness = 'legacy_partial'`; checksums that were not
   recorded at the time stay null — never invented.
3. `cases.content` remains the presentation snapshot the current UI reads until the UI reads the new
   tables and a parity test proves they agree ("expand → migrate → contract").
4. Image bytes move to `image_assets` (copied and hash-verified); `cases.image_data` is kept readable
   until a later contract migration.
5. `predictions` is frozen: writes are off by default (`LIVERSIRA_LEGACY_PREDICTIONS_ENABLED`), owners
   can still read and delete. `patient_label` is never migrated into any patient entity.

## Consequences

Every migration is additive with a working downgrade and is exercised up/down/up on SQLite and
PostgreSQL by `tests/test_deploy.py`.
