"""The review order of a case: critical flags, then review flags, then counts above 0 from C3

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-15

Additive: one nullable column on ``cases``, filled for existing cases from their stored content with
the same rule as new ones (``liversira_api.cases.review_priority``, copied here so this migration
never changes when that function does).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _priority(content: dict) -> int | None:
    report = content.get("report") or {}
    result = report.get("result") or {}
    severities = {f.get("severity", "review") for f in result.get("review_flags") or []} - {"info"}
    if "critical" in severities:
        return 1
    if severities or content.get("flags"):
        return 2
    if result.get("count_source") == "C3" and result.get("lesion_count") not in (None, "0", 0):
        return 3
    return None


def upgrade() -> None:
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.add_column(sa.Column("review_priority", sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f("ix_cases_review_priority"), ["review_priority"], unique=False)

    cases = sa.table("cases", sa.column("id", sa.Integer), sa.column("content", sa.JSON),
                     sa.column("review_priority", sa.Integer))
    bind = op.get_bind()
    for row in bind.execute(sa.select(cases.c.id, cases.c.content)).mappings().all():
        priority = _priority(row["content"] or {})
        if priority is not None:
            bind.execute(sa.update(cases).where(cases.c.id == row["id"]).values(review_priority=priority))


def downgrade() -> None:
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_cases_review_priority"))
        batch_op.drop_column("review_priority")
