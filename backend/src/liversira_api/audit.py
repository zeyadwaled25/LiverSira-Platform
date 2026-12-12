"""The append-only audit trail (audit Slice 3, R-AU-01, constitution §11).

``record`` adds one ``AuditEvent`` to the caller's session; it is committed with the action it
describes, so an action and its audit event succeed or fail together. Events carry identifiers and
outcomes only: never report text, image data, names or model outputs.
"""

import hashlib
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from liversira_api.models import AuditEvent

SUCCESS, DENIED, FAILURE = "success", "denied", "failure"


def client_of(request: Request | None, secret: str = "") -> str | None:
    """A salted hash of the caller's address: enough to group events, not to identify a person."""
    host = request.client.host if request is not None and request.client else None
    if not host:
        return None
    return hashlib.sha256(f"{secret}:{host}".encode("utf-8")).hexdigest()[:16]


def record(db: Session, action: str, *, actor: Any = None, target_type: str | None = None,
           target_id: Any = None, outcome: str = SUCCESS, request: Request | None = None,
           details: dict[str, Any] | None = None, commit: bool = False) -> AuditEvent:
    """Add an audit event. ``actor``: an ``Actor``, a ``User`` or None (an anonymous caller)."""
    user_id = getattr(actor, "user_id", None) or getattr(actor, "id", None)
    role = getattr(actor, "role", None) or getattr(actor, "primary_role", None)
    secret = request.app.state.settings.jwt_secret if request is not None else ""
    event = AuditEvent(
        actor_user_id=user_id, actor_role=role, action=action, target_type=target_type,
        target_id=None if target_id is None else str(target_id), outcome=outcome,
        correlation_id=getattr(request.state, "correlation_id", None) if request is not None else None,
        client=client_of(request, secret), details=details)
    db.add(event)
    if commit:
        db.commit()
    return event


def record_retention_delete(db: Session):
    """``on_delete`` for ``retention.purge_expired``: one event per expired case."""
    def on_delete(case) -> None:
        record(db, "case.retention_delete", target_type="case", target_id=case.id,
               details={"owner_user_id": case.user_id, "expires_at": str(case.expires_at)})
    return on_delete
