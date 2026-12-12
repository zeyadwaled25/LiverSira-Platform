"""Doctor profiles and verification history

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-12

Additive (audit Slice 4). No profile is created for existing accounts: they are NOT_SUBMITTED until
the doctor applies, and nobody is verified by a migration (R-DV-02).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "doctor_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("license_number", sa.String(length=64), nullable=False),
        sa.Column("license_authority", sa.String(length=120), nullable=False),
        sa.Column("specialty", sa.String(length=120), nullable=False),
        sa.Column("institution", sa.String(length=200), nullable=True),
        sa.Column("country", sa.String(length=2), server_default="EG", nullable=False),
        sa.Column("verification_status", sa.String(length=16), server_default="NOT_SUBMITTED", nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_table(
        "doctor_verifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("profile_id", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(length=16), nullable=False),
        sa.Column("to_status", sa.String(length=16), nullable=False),
        sa.Column("event", sa.String(length=24), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("snapshot", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["profile_id"], ["doctor_profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("doctor_verifications", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_doctor_verifications_profile_id"), ["profile_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("doctor_verifications", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_doctor_verifications_profile_id"))
    op.drop_table("doctor_verifications")
    op.drop_table("doctor_profiles")
