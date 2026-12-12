"""Platform-owned contracts for AI results.

They wrap the AI package's outputs; they never reshape or reinterpret them. A record has

- ``status``: one of ``INFERENCE_STATUSES``. ``succeeded`` means the model ran and returned an
  output; ``rejected_input`` means the AI package itself refused the input (for example a coloured
  frame); ``failed`` means the model could not run on this input; ``not_ready`` and ``abstained``
  are the NLP field statuses when a whole record has nothing else to say.
- ``output``: the AI package's own output, stored verbatim.
- ``provenance``: what is needed to trace the output to exact artifacts (``CV_PROVENANCE_KEYS``,
  ``NLP_PROVENANCE_KEYS``), read from the AI package's frozen files at load time.
"""

from dataclasses import dataclass, field
from typing import Any, Literal

CONTRACT_VERSION = "1"
InferenceKind = Literal["cv", "nlp"]
InferenceStatus = Literal["succeeded", "rejected_input", "failed", "not_ready", "abstained"]
INFERENCE_STATUSES: tuple[str, ...] = ("succeeded", "rejected_input", "failed", "not_ready", "abstained")

# A complete record has a non-empty value for each of these.
CV_PROVENANCE_KEYS = ("model_name", "model_version", "artifact_checksums", "calibration_version",
                      "preprocessing_version")
NLP_PROVENANCE_KEYS = ("model_name", "model_version", "artifact_checksums", "pipeline_versions",
                       "upstream_preprocessing")

COMPLETE = "complete"
PARTIAL = "partial"
LEGACY_PARTIAL = "legacy_partial"  # backfilled from a case saved before Slice 1


@dataclass
class InferenceRecord:
    kind: InferenceKind
    status: InferenceStatus
    output: dict[str, Any] | None
    provenance: dict[str, Any] = field(default_factory=dict)
    input_sha256: str | None = None
    input_validation: dict[str, Any] | None = None

    def completeness(self) -> str:
        keys = CV_PROVENANCE_KEYS if self.kind == "cv" else NLP_PROVENANCE_KEYS
        return COMPLETE if all(self.provenance.get(k) for k in keys) else PARTIAL


def cv_status(raw_status: str | None) -> InferenceStatus:
    """The AI package's CV status (``ok`` / ``rejected``) in the contract's words."""
    return {"ok": "succeeded", "rejected": "rejected_input"}.get(raw_status or "", "failed")
