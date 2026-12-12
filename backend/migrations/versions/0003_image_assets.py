"""Image assets, data attestation and retention expiry

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-12

Additive (audit Slice 2, ADR 0002 step 4). Each existing case's image is copied from
``cases.image_data`` into ``image_assets`` and the copy is checked against ``cases.image_sha256``;
a mismatch stops the migration (nothing is changed). ``cases.image_data`` keeps its bytes so the
previous version of the app still works; a later contract migration removes the column.
"""

import hashlib
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.add_column(sa.Column("data_attestation", sa.String(length=48), nullable=True))
        batch_op.add_column(sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index(batch_op.f("ix_cases_expires_at"), ["expires_at"], unique=False)

    assets = op.create_table(
        "image_assets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("storage_backend", sa.String(length=16), nullable=False),
        sa.Column("storage_key", sa.String(length=255), nullable=True),
        sa.Column("media_type", sa.String(length=32), nullable=False),
        sa.Column("original_sha256", sa.String(length=64), nullable=False),
        sa.Column("stored_sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("metadata_stripped", sa.Boolean(), nullable=False),
        sa.Column("uploaded_by_id", sa.Integer(), nullable=True),
        sa.Column("data", sa.LargeBinary(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id"),
    )

    cases = sa.table("cases", sa.column("id", sa.Integer), sa.column("user_id", sa.Integer),
                     sa.column("image_type", sa.String), sa.column("image_sha256", sa.String),
                     sa.column("image_data", sa.LargeBinary), sa.column("created_at", sa.DateTime(timezone=True)))
    bind = op.get_bind()
    for case in bind.execute(sa.select(cases).where(cases.c.image_data.is_not(None))).mappings():
        data = bytes(case["image_data"])
        digest = hashlib.sha256(data).hexdigest()
        if digest != case["image_sha256"]:
            raise RuntimeError(f"case {case['id']}: stored image does not match its SHA-256; not copying")
        bind.execute(assets.insert().values(
            case_id=case["id"], storage_backend="database", media_type=case["image_type"],
            original_sha256=digest, stored_sha256=digest, size_bytes=len(data), metadata_stripped=False,
            uploaded_by_id=case["user_id"], data=data, created_at=case["created_at"]))


def downgrade() -> None:
    # Cases made after 0003 have their bytes only in image_assets: put them back first.
    bind = op.get_bind()
    assets = sa.table("image_assets", sa.column("case_id", sa.Integer), sa.column("data", sa.LargeBinary))
    cases = sa.table("cases", sa.column("id", sa.Integer), sa.column("image_data", sa.LargeBinary))
    for asset in bind.execute(sa.select(assets)).mappings():
        bind.execute(cases.update().where(cases.c.id == asset["case_id"], cases.c.image_data.is_(None))
                     .values(image_data=asset["data"]))
    op.drop_table("image_assets")
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_cases_expires_at"))
        batch_op.drop_column("expires_at")
        batch_op.drop_column("data_attestation")
