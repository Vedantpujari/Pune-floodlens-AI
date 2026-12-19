"""Explainable street-level flood risk assessment model."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin


class RiskAssessment(Base, TimestampMixin):
    """Stores transparent rule-based risk score, priority, and factor breakdown per road segment."""

    __tablename__ = "risk_assessments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    road_segment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("road_segments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    incident_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    priority_category: Mapped[str] = mapped_column(
        String(32), default="UNKNOWN", index=True, nullable=False
    )
    evidence_quality: Mapped[str] = mapped_column(
        String(32), default="INSUFFICIENT_EVIDENCE", nullable=False
    )
    contributing_factors: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    model_version: Mapped[str] = mapped_column(
        String(64), default="floodlens-rule-risk-v1.0", nullable=False
    )
    last_observation_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    disclaimer: Mapped[str] = mapped_column(
        String(500),
        default=(
            "Transparent rule-based prioritization only; not a scientifically validated "
            "hydrodynamic flood prediction model. Missing data is marked UNKNOWN."
        ),
        nullable=False,
    )
