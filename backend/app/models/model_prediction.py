"""AI image classification prediction and human verification tracking model."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin


class ModelPrediction(Base, TimestampMixin):
    """Stores computer vision inference outputs, version metadata, and human review."""

    __tablename__ = "model_predictions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    report_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("reports.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    media_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("report_media.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )

    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    predicted_category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    class_probabilities: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    preprocessing_summary: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    human_verified_label: Mapped[Optional[str]] = mapped_column(
        String(64), index=True, nullable=True
    )
    human_verified_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    human_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    human_review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    disclaimer: Mapped[str] = mapped_column(
        String(500),
        default=(
            "Visual classification estimates surface waterlogging appearance only; "
            "it is never an exact measurement of water depth."
        ),
        nullable=False,
    )
