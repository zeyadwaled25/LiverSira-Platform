"""Bring the database up to date before the API starts: Alembic, made safe for the deployed database.

    python -m liversira_api.migrate          # the database in LIVERSIRA_DATABASE_URL

Used by the Docker image (``deploy/start.sh``) and the Hugging Face Space (``app.py``). Compared with
a plain ``alembic upgrade head``, it

- runs everything in **one transaction**: on PostgreSQL a migration that fails leaves the database
  exactly as it was, and the old version of the app keeps working on it;
- takes a **lock** (PostgreSQL ``pg_advisory_xact_lock``), so two starts at once (a restart that
  overlaps the old container) never migrate the same database together. It is released with the
  transaction, so it also works through Neon's pooled (PgBouncer) connection strings;
- **adopts** a database whose tables were made by ``create_all`` before migrations existed: when
  the three tables are there with exactly the columns of the first migration, it records that
  migration as done instead of creating the tables again, and keeps every row. Any other unversioned
  schema stops the start with an error rather than guessing.
"""

import logging
import os
import zlib
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, inspect, text

from liversira_api.db import describe, make_engine, round_trip_ms

log = logging.getLogger(__name__)

# backend/alembic.ini: next to src/, in the repository, the Docker image and the Space's bundle.
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"
DEFAULT_URL = "sqlite:///./liversira.db"

# The first migration (0001_initial_tables.py) and the columns it creates. Never edit: it describes
# databases that already exist. Later migrations change the schema; this stays as it is.
BASELINE = "0001"
BASELINE_TABLES = {
    "users": {"id", "email", "full_name", "password_hash", "created_at"},
    "cases": {"id", "user_id", "image_name", "image_type", "image_sha256", "image_data", "report_text",
              "same_exam", "image_label", "image_status", "report_status", "flag_count", "flag_fields",
              "content", "created_at"},
    "predictions": {"id", "user_id", "kind", "patient_label", "status", "summary", "score", "needs_review",
                    "input_name", "input_sha256", "input_text", "result", "created_at"},
}
LOCK_KEY = zlib.crc32(b"liversira-migrations")


def alembic_config(connection: Connection | None = None) -> Config:
    config = Config(str(ALEMBIC_INI))
    if connection is not None:
        config.attributes["connection"] = connection  # migrations/env.py runs on it
    return config


def head_revision() -> str | None:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def current_revision(connection: Connection) -> str | None:
    return MigrationContext.configure(connection).get_current_revision()


def is_pre_migration_baseline(connection: Connection) -> bool:
    """True for a database with no revision recorded that holds exactly the first migration's tables.

    False for an empty database (nothing of ours yet). Raises for anything in between.
    """
    tables = set(inspect(connection).get_table_names())
    ours = tables & BASELINE_TABLES.keys()
    if not ours:
        return False
    found = {name: {c["name"] for c in inspect(connection).get_columns(name)} for name in sorted(ours)}
    if found != BASELINE_TABLES:
        raise RuntimeError(
            "The database has LiverSira tables but no migration history (alembic_version), and they do "
            f"not match the first migration ({BASELINE}): {found}. Not touching it. Compare it with "
            "backend/migrations/versions/ and run `alembic stamp <revision>` for the one it matches.")
    return True


def upgrade_database(url: str) -> str | None:
    """Migrate the database at ``url`` to the newest revision. Returns that revision."""
    engine = make_engine(url)
    try:
        with engine.begin() as connection:
            if connection.dialect.name == "postgresql":
                connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})
            before = current_revision(connection)
            config = alembic_config(connection)
            if before is None and is_pre_migration_baseline(connection):
                log.warning("Database made before migrations: recording %s as done, keeping its data", BASELINE)
                command.stamp(config, BASELINE)
                before = BASELINE
            command.upgrade(config, "head")
            after = current_revision(connection)
        print(f"Database schema: {before or 'empty'} -> {after}" if before != after
              else f"Database schema up to date ({after})", flush=True)
        with engine.connect() as connection:
            print(f"Database: {describe(url)}; round trip {round_trip_ms(connection):.1f} ms "
                  "(median of 5 SELECT 1)", flush=True)
        return after
    finally:
        engine.dispose()


def check_database_is_current(url: str) -> None:
    """Raise unless the database is at the newest revision (the API's check at start in production)."""
    engine = make_engine(url)
    try:
        with engine.connect() as connection:
            current = current_revision(connection)
    finally:
        engine.dispose()
    head = head_revision()
    if current != head:
        raise RuntimeError(f"The database schema is at {current or 'nothing'}, the code needs {head}: "
                           "run `python -m liversira_api.migrate` first (deploy/start.sh does).")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
    upgrade_database(os.environ.get("LIVERSIRA_DATABASE_URL", DEFAULT_URL))


if __name__ == "__main__":
    main()
