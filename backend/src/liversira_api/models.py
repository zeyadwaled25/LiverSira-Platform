"""Database tables: users, their cases and their predictions."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from liversira_api.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    predictions: Mapped[list["Prediction"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    cases: Mapped[list["Case"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Prediction(Base):
    """One run of a model for a user. ``result`` keeps the model's full output as JSON."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # "image" or "report"
    patient_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(16))  # "ok" or "rejected"
    summary: Mapped[str] = mapped_column(String(200))
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    input_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    input_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    input_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped[User] = relationship(back_populates="predictions")


class Case(Base):
    """One case: an ultrasound image and, optionally, the report from the same examination.

    ``content`` is what the Case review screen shows (``cases.build_case``), with both models' outputs.
    The image is kept so the case can be reviewed again from the history; deleting the case deletes it.
    """

    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    image_name: Mapped[str] = mapped_column(String(255))
    image_type: Mapped[str] = mapped_column(String(32))
    image_sha256: Mapped[str] = mapped_column(String(64))
    # Deferred: the history list does not load the images.
    image_data: Mapped[bytes] = deferred(mapped_column(LargeBinary))
    report_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    same_exam: Mapped[bool] = mapped_column(Boolean, default=False)
    image_label: Mapped[str | None] = mapped_column(String(32), nullable=True)  # "HCC-like", "hemangioma-like"
    image_status: Mapped[str] = mapped_column(String(16))  # "ok" or "rejected"
    report_status: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "ok", "unavailable" or None
    flag_count: Mapped[int] = mapped_column(Integer, default=0)
    flag_fields: Mapped[list[str]] = mapped_column(JSON, default=list)
    content: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped[User] = relationship(back_populates="cases")
