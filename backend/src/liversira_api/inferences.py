"""Store AI inference records (``ai_inferences``) and the model versions they ran (``model_versions``).

Insert-only: nothing here updates or deletes a record. A record leaves the database only with its
case (the owner deletes the case, the retention job expires it, or the account is deleted).
"""

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from liversira_api.ai import registry
from liversira_api.ai.contracts import InferenceRecord
from liversira_api.models import AIInference, Case, ModelVersion


def checksum_of(checksums: dict[str, Any] | None) -> str:
    return hashlib.sha256(json.dumps(checksums or {}, sort_keys=True).encode("utf-8")).hexdigest()


def ensure_model_version(db: Session, kind: str, provenance: dict[str, Any]) -> None:
    version = provenance.get("model_version")
    if not version or db.scalar(select(ModelVersion.id).where(ModelVersion.version == version)):
        return
    db.add(ModelVersion(kind=kind, name=provenance.get("model_name") or kind, version=version,
                        artifact_checksum=checksum_of(provenance.get("artifact_checksums")),
                        model_card_ref=registry.MODEL_CARDS.get(kind),
                        validation_status=registry.VALIDATION_STATUS, release_status=registry.RELEASE_STATUS))


def add_inference(db: Session, case: Case, record: InferenceRecord, correlation_id: str | None) -> AIInference:
    p = record.provenance
    row = AIInference(
        kind=record.kind, status=record.status, model_name=p.get("model_name"), model_version=p.get("model_version"),
        artifact_checksums=p.get("artifact_checksums"), preprocessing_version=p.get("preprocessing_version"),
        calibration_version=p.get("calibration_version"), pipeline_versions=p.get("pipeline_versions"),
        upstream_preprocessing=p.get("upstream_preprocessing"), input_sha256=record.input_sha256,
        input_validation=record.input_validation, runtime=p.get("runtime"), output=record.output,
        ai_repo_commit=p.get("ai_repo_commit"), correlation_id=correlation_id,
        provenance_completeness=record.completeness(),
    )
    case.inferences.append(row)
    ensure_model_version(db, record.kind, p)
    return row
