"""AI inference records and model versions; case visibility, type, review state and liver confirmation

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-12

Additive only (audit Slice 1, ADR 0002). Every existing case gets one ``ai_inferences`` row per model
that ran, copied from its ``content`` document, with ``provenance_completeness = 'legacy_partial'``:
checksums, calibration and preprocessing versions were not recorded then and stay null. ``content``
itself is left as it is, so the previous version of the app keeps working on this schema.
"""

import hashlib
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CV_OUTPUT_KEYS = ("status", "decision", "p_hcc", "threshold", "colored_fraction", "warning", "note")
NLP_PRESENTATION_KEYS = ("lesion_statement", "explanation", "caveats", "model")


def upgrade() -> None:
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.add_column(sa.Column("liver_confirmed", sa.Boolean(), nullable=True))
        batch_op.add_column(sa.Column("visibility_state", sa.String(length=16), server_default="PRIVATE",
                                      nullable=False))
        batch_op.add_column(sa.Column("case_type", sa.String(length=16), server_default="research", nullable=False))
        batch_op.add_column(sa.Column("review_state", sa.String(length=24), server_default="NOT_STARTED",
                                      nullable=False))
        batch_op.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))

    inferences = op.create_table(
        "ai_inferences",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("model_name", sa.String(length=120), nullable=True),
        sa.Column("model_version", sa.String(length=160), nullable=True),
        sa.Column("artifact_checksums", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("preprocessing_version", sa.String(length=64), nullable=True),
        sa.Column("calibration_version", sa.String(length=80), nullable=True),
        sa.Column("pipeline_versions", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("upstream_preprocessing", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("input_sha256", sa.String(length=64), nullable=True),
        sa.Column("input_validation", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("runtime", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("output", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("ai_repo_commit", sa.String(length=40), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        sa.Column("provenance_completeness", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("ai_inferences", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_ai_inferences_case_id"), ["case_id"], unique=False)

    op.create_table(
        "model_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("version", sa.String(length=160), nullable=False),
        sa.Column("artifact_checksum", sa.String(length=64), nullable=False),
        sa.Column("model_card_ref", sa.String(length=200), nullable=True),
        sa.Column("validation_status", sa.String(length=32), server_default="RESEARCH_ONLY", nullable=False),
        sa.Column("release_status", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version"),
    )

    _backfill(inferences)


def _backfill(inferences: sa.Table) -> None:
    cases = sa.table("cases", sa.column("id", sa.Integer), sa.column("image_sha256", sa.String),
                     sa.column("report_text", sa.Text), sa.column("content", sa.JSON),
                     sa.column("created_at", sa.DateTime(timezone=True)))
    bind = op.get_bind()
    rows = []
    for case in bind.execute(sa.select(cases)).mappings():
        content = case["content"] or {}
        common = {"case_id": case["id"], "created_at": case["created_at"],
                  "provenance_completeness": "legacy_partial"}
        image = (content.get("image") or {}).get("result")
        if image:
            status = {"ok": "succeeded", "rejected": "rejected_input"}.get(image.get("status"), "failed")
            rows.append({**common, "id": str(uuid.uuid4()), "kind": "cv", "status": status,
                         "model_name": image.get("model"), "input_sha256": case["image_sha256"],
                         "output": {k: image.get(k) for k in CV_OUTPUT_KEYS}})
        report = content.get("report")
        text_sha = hashlib.sha256(case["report_text"].encode("utf-8")).hexdigest() if case["report_text"] else None
        if report and report.get("status") == "ok" and report.get("result"):
            result = report["result"]
            rows.append({**common, "id": str(uuid.uuid4()), "kind": "nlp", "status": "succeeded",
                         "model_name": result.get("model"), "input_sha256": text_sha,
                         "pipeline_versions": result.get("versions"),
                         "output": {k: v for k, v in result.items() if k not in NLP_PRESENTATION_KEYS}})
        elif report and report.get("status") == "unavailable":
            rows.append({**common, "id": str(uuid.uuid4()), "kind": "nlp", "status": "failed",
                         "input_sha256": text_sha, "output": {"error": report.get("detail")}})
    if rows:
        # One shape for every row (executemany): the columns a legacy row has no value for stay null.
        columns = [c.name for c in inferences.columns]
        op.bulk_insert(inferences, [{c: row.get(c) for c in columns} for row in rows])


def downgrade() -> None:
    op.drop_table("model_versions")
    with op.batch_alter_table("ai_inferences", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_ai_inferences_case_id"))
    op.drop_table("ai_inferences")
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("review_state")
        batch_op.drop_column("case_type")
        batch_op.drop_column("visibility_state")
        batch_op.drop_column("liver_confirmed")
