"""Field inspection task and verification evidence model."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin, utc_now


class Inspection(Base, TimestampMixin):
    """Tracks field worker assignments, site notes, photo evidence, and verification outcomes."""

    __tablename__ = "inspections"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    inspection_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    road_segment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("road_segments.id", ondelete="SET NULL"),
        nullable=True,
    )
    assigned_to_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    assigned_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(32), default="ASSIGNED", index=True, nullable=False
    )
    priority: Mapped[str] = mapped_column(String(32), default="MEDIUM", nullable=False)
    inspection_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    outcome_verification_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    outcome_road_accessibility: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    evidence_storage_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    evidence_content_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
