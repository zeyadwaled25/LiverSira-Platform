"""Clinical reviews, decisions and patient reports; cases.patient_id and care_link_id

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-12

Additive (audit Slice 6): four new tables and two nullable columns on ``cases``. Existing cases keep
``patient_id`` null: they are doctors" private research cases, never shown to a patient (ADR 0002).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table("clinical_decisions",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("case_id", sa.Integer(), nullable=False),
    sa.Column("decided_by_user_id", sa.Integer(), nullable=True),
    sa.Column("kind", sa.String(length=32), nullable=False),
    sa.Column("rationale", sa.Text(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id")
    )
    with op.batch_alter_table("clinical_decisions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_clinical_decisions_case_id"), ["case_id"], unique=False)

    op.create_table("clinical_reviews",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("case_id", sa.Integer(), nullable=False),
    sa.Column("reviewer_user_id", sa.Integer(), nullable=True),
    sa.Column("acknowledged_flags", sa.JSON(), nullable=False),
    sa.Column("interpretation", sa.Text(), nullable=False),
    sa.Column("next_action", sa.String(length=32), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id")
    )
    with op.batch_alter_table("clinical_reviews", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_clinical_reviews_case_id"), ["case_id"], unique=False)

    op.create_table("patient_reports",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("case_id", sa.Integer(), nullable=False),
    sa.Column("patient_id", sa.Integer(), nullable=False),
    sa.Column("status", sa.String(length=16), nullable=False),
    sa.Column("created_by_user_id", sa.Integer(), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("published_revision_id", sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["patient_id"], ["patient_profiles.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("case_id")
    )
    with op.batch_alter_table("patient_reports", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_patient_reports_patient_id"), ["patient_id"], unique=False)

    op.create_table("report_revisions",
    sa.Column("id", sa.Integer(), nullable=False),
    sa.Column("patient_report_id", sa.Integer(), nullable=False),
    sa.Column("revision_no", sa.Integer(), nullable=False),
    sa.Column("body", sa.Text(), nullable=False),
    sa.Column("reason", sa.String(length=500), nullable=True),
    sa.Column("author_user_id", sa.Integer(), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(["patient_report_id"], ["patient_reports.id"], ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id")
    )
    with op.batch_alter_table("report_revisions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_report_revisions_patient_report_id"), ["patient_report_id"], unique=False)

    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.add_column(sa.Column("patient_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("care_link_id", sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f("ix_cases_patient_id"), ["patient_id"], unique=False)
        batch_op.create_foreign_key("fk_cases_patient_id", "patient_profiles", ["patient_id"], ["id"], ondelete="RESTRICT")
        batch_op.create_foreign_key("fk_cases_care_link_id", "care_links", ["care_link_id"], ["id"], ondelete="SET NULL")



def downgrade() -> None:
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_constraint("fk_cases_care_link_id", type_="foreignkey")
        batch_op.drop_constraint("fk_cases_patient_id", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_cases_patient_id"))
        batch_op.drop_column("care_link_id")
        batch_op.drop_column("patient_id")

    with op.batch_alter_table("report_revisions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_report_revisions_patient_report_id"))

    op.drop_table("report_revisions")
    with op.batch_alter_table("patient_reports", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_patient_reports_patient_id"))

    op.drop_table("patient_reports")
    with op.batch_alter_table("clinical_reviews", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_clinical_reviews_case_id"))

    op.drop_table("clinical_reviews")
    with op.batch_alter_table("clinical_decisions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_clinical_decisions_case_id"))

    op.drop_table("clinical_decisions")
