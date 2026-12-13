"""The patient's medical record: history entries (procedures, medicines, conditions, allergies) and lab results

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-13

Additive: two new tables, both tied to ``patient_profiles`` (Phase 2). Nothing existing changes.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("medical_history_entries",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("patient_id", sa.Integer(), nullable=False),
    sa.Column("kind", sa.String(length=16), nullable=False),
    sa.Column("name", sa.String(length=200), nullable=False),
    sa.Column("detail", sa.Text(), nullable=True),
    sa.Column("started_on", sa.Date(), nullable=True),
    sa.Column("ended_on", sa.Date(), nullable=True),
    sa.Column("recorded_by_user_id", sa.Integer(), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("ended_by_user_id", sa.Integer(), nullable=True),
    sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("removed_by_user_id", sa.Integer(), nullable=True),
    sa.Column("removed_reason", sa.String(length=500), nullable=True),
    sa.ForeignKeyConstraint(["patient_id"], ["patient_profiles.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id")
    )
    with op.batch_alter_table("medical_history_entries", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_medical_history_entries_patient_id"), ["patient_id"], unique=False)

    op.create_table("lab_results",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("patient_id", sa.Integer(), nullable=False),
    sa.Column("taken_on", sa.Date(), nullable=False),
    sa.Column("results", sa.JSON(), nullable=False),
    sa.Column("note", sa.String(length=500), nullable=True),
    sa.Column("recorded_by_user_id", sa.Integer(), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("removed_by_user_id", sa.Integer(), nullable=True),
    sa.Column("removed_reason", sa.String(length=500), nullable=True),
    sa.ForeignKeyConstraint(["patient_id"], ["patient_profiles.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id")
    )
    with op.batch_alter_table("lab_results", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_lab_results_patient_id"), ["patient_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("lab_results", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_lab_results_patient_id"))

    op.drop_table("lab_results")
    with op.batch_alter_table("medical_history_entries", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_medical_history_entries_patient_id"))

    op.drop_table("medical_history_entries")
