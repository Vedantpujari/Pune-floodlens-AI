"""Waterlogging incident model aggregating verified/unverified field observations."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin, utc_now
from app.db.types import SpatialGeometry


class Incident(Base, TimestampMixin):
    """Geospatial waterlogging incident tracked across Wakad."""

    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    incident_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    severity: Mapped[str] = mapped_column(String(32), default="UNKNOWN", index=True, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="UNVERIFIED", index=True, nullable=False
    )
    priority_level: Mapped[str] = mapped_column(
        String(32), default="MEDIUM", index=True, nullable=False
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
    report_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    first_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    last_observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    data_source: Mapped[str] = mapped_column(
        String(128), default="Citizen Report", nullable=False
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    reports = relationship("Report", back_populates="incident")
