# Runbook: backup and restore

The data lives in one PostgreSQL database (Neon in the demo). Images are stored in the database too
(`image_assets.data`, `ImageStorage` "database" backend), so a database backup is a full backup.

## Before every deploy that adds a migration

1. Neon console → **Branches → Create branch** from `main` (name it `before-<migration>-<date>`).
   It is an instant copy and costs nothing on the free plan.
2. Deploy. The Space runs `python -m liversira_api.migrate` in one transaction: a failed migration
   changes nothing and the Space log shows the error.
3. Keep the branch until the new version has run for a few days, then delete it.

## Regular backups

- Neon keeps point-in-time history for its retention window (see the project's plan). For a copy
  outside Neon, run from any machine with the database URL:

  ```bash
  pg_dump --format=custom --no-owner "$LIVERSIRA_DATABASE_URL" > liversira-$(date +%F).dump
  ```

- Store dumps encrypted and only where the team agreed (they hold account e-mails, password hashes,
  the audit trail and, with Phase 2 on, synthetic patient data). Delete them per the retention plan.

## Restore

1. Stop writes: pause the Space (Settings → Pause) or set `LIVERSIRA_REGISTRATION_OPEN=false` for a
   partial restore.
2. Either point the Space at a Neon branch made from the wanted point in time (Branches → Create
   branch → *from a point in time*) by changing `LIVERSIRA_DATABASE_URL`, or restore a dump into an
   empty database:

   ```bash
   pg_restore --no-owner --dbname "$NEW_DATABASE_URL" liversira-2026-12-12.dump
   python -m liversira_api.migrate   # with LIVERSIRA_DATABASE_URL=$NEW_DATABASE_URL: brings it to the newest migration
   ```

3. Start the Space and run `python deploy/smoke_test.py https://<space>.hf.space`.
4. Record the restore in the incident log (what, from when, who decided).

## Undoing a migration

Every migration has a tested `downgrade`. Prefer restoring the pre-deploy branch. If that is not
possible: `alembic downgrade <previous revision>` with the old code checked out, then redeploy the
old code. Downgrades of `0003` copy images back into `cases.image_data`; downgrades of `0006`/`0007`
drop the Phase 2 tables and their (synthetic) data.
