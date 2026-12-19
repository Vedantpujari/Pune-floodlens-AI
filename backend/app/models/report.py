"""Citizen or field waterlogging report model."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin, utc_now
from app.db.types import SpatialGeometry


class Report(Base, TimestampMixin):
    """Individual waterlogging observation submitted by a citizen or field worker."""

    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tracking_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    reported_severity: Mapped[str] = mapped_column(
        String(32), default="SIGNIFICANT", nullable=False
    )
    latitude: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    geometry: Mapped[Any] = mapped_column(SpatialGeometry("POINT", srid=4326), nullable=False)
    locality: Mapped[str] = mapped_column(
        String(120), default="Wakad, Pimpri-Chinchwad", nullable=False
    )

    road_segment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("road_segments.id", ondelete="SET NULL"), nullable=True
    )
    incident_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )

    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), default="UNVERIFIED", index=True, nullable=False
    )
    reporter_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    data_source: Mapped[str] = mapped_column(
        String(128), default="Citizen Submission", nullable=False
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    incident = relationship("Incident", back_populates="reports")
    media_items = relationship(
        "ReportMedia", back_populates="report", cascade="all, delete-orphan"
    )
