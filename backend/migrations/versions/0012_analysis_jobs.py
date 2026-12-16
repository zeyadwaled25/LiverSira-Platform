"""Background case analysis: the analysis_jobs table

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-16

Additive: one new table. ``POST /api/cases`` with ``Prefer: respond-async`` answers 202 at once and
analyses the case in a worker; the app polls the job (``GET /api/cases/jobs/{id}``). A job row holds
only its status, the case it made, or the error the synchronous request would have answered.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("analysis_jobs",
    sa.Column("id", sa.String(length=32), nullable=False),
    sa.Column("user_id", sa.Integer(), nullable=False),
    sa.Column("status", sa.String(length=16), nullable=False),
    sa.Column("case_id", sa.Integer(), nullable=True),
    sa.Column("error_status", sa.Integer(), nullable=True),
    sa.Column("error_detail", sa.String(length=300), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="SET NULL"),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id")
    )
    with op.batch_alter_table("analysis_jobs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_analysis_jobs_created_at"), ["created_at"], unique=False)
        batch_op.create_index(batch_op.f("ix_analysis_jobs_user_id"), ["user_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("analysis_jobs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_analysis_jobs_user_id"))
        batch_op.drop_index(batch_op.f("ix_analysis_jobs_created_at"))
    op.drop_table("analysis_jobs")
