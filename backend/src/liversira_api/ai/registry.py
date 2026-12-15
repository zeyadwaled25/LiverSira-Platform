"""Model metadata read from the AI package's own frozen files, never typed in by hand.

Nothing here loads a model or imports torch: the About page and every inference record can say
exactly which artifacts would run, even before the models are loaded.

- Image model: ``models/cv/square_layer4_rrc/calibration.json`` lists the checkpoints' SHA-256 (the AI
  package refuses to load a checkpoint that does not match), the temperature and the thresholds;
  ``config.yaml`` names the preprocessing.
- Report pipeline: ``results/nlp/phase8/candidates_freeze.json`` holds the SHA-256 of every file the
  routed pipeline runs (``liversira_ai.nlp.pipeline.FROZEN_FILES``); ``Pipeline.load`` refuses to run
  if one differs. NLP release 1.0.0 (``liversira_ai.nlp.release``) adds a manifest,
  ``results/nlp/release/nlp_1.0.0.json``, of the code around them; the adapter refuses to serve the
  pipeline if ``check_release`` finds a file that differs from it.
"""

import hashlib
import json
import logging
import os
import platform
from functools import lru_cache
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

CV_MODEL_DIR = Path("models") / "cv" / "square_layer4_rrc"
NLP_FREEZE = Path("results") / "nlp" / "phase8" / "candidates_freeze.json"
NLP_ROUTING = Path("results") / "nlp" / "phase8" / "phase8_results.json"
NLP_MONITOR_BASELINE = Path("results") / "nlp" / "phase10" / "monitor_validation.json"
AI_COMMIT_FILE = "AI_COMMIT"  # written into the deploy bundle's ml/ by make_space.py (it has no .git)

# Validation and release status of every model this Platform serves (baseline §2.2 ModelVersion).
VALIDATION_STATUS = "RESEARCH_ONLY"
RELEASE_STATUS = "NOT_RELEASED_FOR_CLINICAL_USE"
MODEL_CARDS = {"cv": "ml/docs/cv/model_card.md", "nlp": "ml/docs/nlp/model_card.md"}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ai_repo_commit(ml_root: Path) -> str | None:
    """The LiverSira-AI commit the models come from: the bundle's AI_COMMIT file, the submodule's git
    HEAD, or ``LIVERSIRA_AI_COMMIT``. None when none of them is there."""
    marker = ml_root / AI_COMMIT_FILE
    if marker.is_file():
        return marker.read_text(encoding="utf-8").strip() or None
    git = ml_root / ".git"
    try:
        if git.is_file():  # a submodule: "gitdir: ../.git/modules/ml"
            git = (ml_root / git.read_text(encoding="utf-8").split(":", 1)[1].strip()).resolve()
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: "):
            ref = head[5:]
            ref_file = git / ref
            if ref_file.is_file():
                return ref_file.read_text(encoding="utf-8").strip()
            packed = git / "packed-refs"
            if packed.is_file():
                for line in packed.read_text(encoding="utf-8").splitlines():
                    if line.endswith(" " + ref):
                        return line.split(" ", 1)[0]
            return None
        return head or None
    except (OSError, IndexError):
        return os.environ.get("LIVERSIRA_AI_COMMIT") or None


def _yaml_value(text: str, section: str, key: str) -> str | None:
    """``section: key`` from a simple YAML file, without a YAML dependency."""
    inside = False
    for line in text.splitlines():
        if not line.startswith(" ") and line.rstrip().endswith(":"):
            inside = line.strip()[:-1] == section
        elif inside and line.strip().startswith(f"{key}:"):
            return line.split(":", 1)[1].strip() or None
    return None


@lru_cache(maxsize=8)
def cv_metadata(ml_root: Path) -> dict[str, Any]:
    """Provenance of the image model, from its frozen calibration and config files."""
    model_dir = ml_root / CV_MODEL_DIR
    calibration_file = model_dir / "calibration.json"
    config_file = model_dir / "config.yaml"
    calibration = json.loads(calibration_file.read_text(encoding="utf-8"))
    config = config_file.read_text(encoding="utf-8")
    calibration_sha = sha256_file(calibration_file)
    preprocessing = _yaml_value(config, "input", "preprocessing")
    resize = _yaml_value(config, "input", "resize")
    threshold_name = calibration["app_threshold"]
    threshold = float(calibration["thresholds"][threshold_name])
    seeds = sorted(calibration["checkpoints"])
    return {
        "model_name": f"CV C2 {calibration.get('model_dir', CV_MODEL_DIR.name)}",
        "model_version": f"C2/{calibration.get('model_dir', CV_MODEL_DIR.name)}@calibration:{calibration_sha[:12]}",
        "artifact_checksums": {**{name: calibration["checkpoints"][name] for name in seeds},
                               "calibration.json": calibration_sha, "config.yaml": sha256_file(config_file)},
        "calibration_version": f"sha256:{calibration_sha}",
        "calibration": {"temperature": calibration["temperature"], "threshold_name": threshold_name,
                        "threshold": threshold},
        "preprocessing_version": f"{preprocessing}/{resize}" if preprocessing and resize else preprocessing,
        "ai_repo_commit": ai_repo_commit(ml_root),
        "label": (f"CV C2 · ensemble of {len(seeds)} seeds · {preprocessing} preprocessing "
                  f"({(resize or '').replace('square_', '')} square) · {threshold_name} threshold {threshold:.3f}"),
    }


@lru_cache(maxsize=8)
def nlp_metadata(ml_root: Path) -> dict[str, Any]:
    """Provenance of the report pipeline, from the Phase 8 freeze, the release manifest and the
    package's version constants."""
    from liversira_ai.nlp import pipeline
    from liversira_ai.nlp.liver_text import LIVER_TEXT_VERSION
    from liversira_ai.nlp.parser_v1_2 import PARSER_VERSION
    from liversira_ai.nlp.release import RELEASE, RELEASE_MANIFEST

    frozen = json.loads((ml_root / NLP_FREEZE).read_text(encoding="utf-8"))["sha256"]
    checksums = {name: frozen.get(name) for name in pipeline.FROZEN_FILES}
    checksums[NLP_FREEZE.as_posix()] = sha256_file(ml_root / NLP_FREEZE)
    checksums[RELEASE_MANIFEST] = sha256_file(ml_root / RELEASE_MANIFEST)
    liver_text_file = "src/liversira_ai/nlp/liver_text.py"
    return {
        "model_name": "NLP pipeline (P1 presence + hybrid H count)",
        "model_version": f"release {RELEASE} · pipeline {pipeline.PIPELINE_VERSION} · parser {PARSER_VERSION}",
        "artifact_checksums": checksums,
        "release": RELEASE,
        "release_manifest": RELEASE_MANIFEST,
        "pipeline_version": pipeline.PIPELINE_VERSION,
        "parser_version": PARSER_VERSION,
        # Pipeline 1.2 does not run the liver-text filter itself ("not run (liver-only input)" in its
        # own record); the Platform runs the frozen filter on the full report first (audit F-02).
        "upstream_preprocessing": {"liver_text_filter": {
            "applied_by": "platform", "function": "liversira_ai.nlp.liver_text.extract_liver_text",
            "version": LIVER_TEXT_VERSION, "module_sha256": frozen.get(liver_text_file)}},
        "ai_repo_commit": ai_repo_commit(ml_root),
        "label": f"NLP release {RELEASE} · pipeline {pipeline.PIPELINE_VERSION} · parser v{PARSER_VERSION}",
    }


@lru_cache(maxsize=8)
def nlp_monitor_baseline(ml_root: Path) -> dict[str, Any] | None:
    """The AI package's monitoring baseline: the pipeline's rates on the 1,389 Validation reports
    (``scripts/nlp/monitor.py --validation``). None when the file is not there (logged)."""
    try:
        return json.loads((ml_root / NLP_MONITOR_BASELINE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        log.warning("no NLP monitoring baseline in %s", ml_root, exc_info=True)
        return None


def runtime(device: Any = None) -> dict[str, Any]:
    """The software the model ran on (audit F-13: the Space runs other torch versions than the AI pins)."""
    info: dict[str, Any] = {"python": platform.python_version()}
    try:
        import torch

        info["torch"] = torch.__version__
    except ImportError:  # the fake models in the tests
        info["torch"] = None
    if device is not None:
        info["device"] = str(device)
    return info


def safe_metadata(kind: str, ml_root: Path) -> dict[str, Any]:
    """``cv_metadata`` or ``nlp_metadata``; an empty dict when the files are not there (logged)."""
    try:
        return (cv_metadata if kind == "cv" else nlp_metadata)(ml_root)
    except Exception:
        log.warning("no %s model metadata in %s", kind, ml_root, exc_info=True)
        return {}
