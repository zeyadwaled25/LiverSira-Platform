"""Composite indexes for the case lists: (user_id | patient_id, created_at DESC, id DESC)

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-16

A doctor's cases (``GET /api/cases``, the dashboard) and a patient's history (``?patient_id=``, the
record, "my examinations") are read newest first, ``ORDER BY created_at DESC, id DESC LIMIT n``.
With these two indexes PostgreSQL reads that page in index order and stops; before, it walked
``ix_cases_created_at`` over every doctor's cases and filtered (EXPLAIN ANALYZE in the pull request).

The new indexes start with ``user_id`` and ``patient_id``, so they also serve the foreign keys and
the equality filters: the single-column ``ix_cases_user_id`` and ``ix_cases_patient_id`` are dropped
(one index less to update per insert). Downgrade puts them back.

Plain ``CREATE INDEX``: the migration runs in one transaction (``liversira_api.migrate``), where
``CONCURRENTLY`` is not allowed. It blocks writes to ``cases`` while it builds, under a second for a
demo-sized table.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_cases_user_id_created_at_id", "cases",
                    ["user_id", sa.text("created_at DESC"), sa.text("id DESC")], unique=False)
    op.create_index("ix_cases_patient_id_created_at_id", "cases",
                    ["patient_id", sa.text("created_at DESC"), sa.text("id DESC")], unique=False)
    op.drop_index("ix_cases_user_id", table_name="cases")
    op.drop_index("ix_cases_patient_id", table_name="cases")


def downgrade() -> None:
    op.create_index("ix_cases_patient_id", "cases", ["patient_id"], unique=False)
    op.create_index("ix_cases_user_id", "cases", ["user_id"], unique=False)
    op.drop_index("ix_cases_patient_id_created_at_id", table_name="cases")
    op.drop_index("ix_cases_user_id_created_at_id", table_name="cases")
