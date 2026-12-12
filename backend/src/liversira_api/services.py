"""Kept for existing imports: the model service now lives in ``liversira_api.ai.adapter`` (Slice 1)."""

from liversira_api.ai.adapter import (  # noqa: F401
    IMAGE_MODEL,
    REPORT_MODEL,
    ModelService,
    Models,
    ModelUnavailable,
    image_response,
    lesion_statement,
    report_response,
)
