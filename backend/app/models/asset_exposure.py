"""Critical infrastructure asset exposure model."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin


class AssetExposure(Base, TimestampMixin):
    """Tracks physical vs road-access exposure of public assets to waterlogging incidents."""

    __tablename__ = "asset_exposures"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("assets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    incident_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    nearest_road_segment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("road_segments.id", ondelete="SET NULL"),
        nullable=True,
    )

    exposure_category: Mapped[str] = mapped_column(
        String(32), default="INSUFFICIENT_INFO", index=True, nullable=False
    )
    distance_to_incident_meters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    affected_access_roads_count: Mapped[int] = mapped_column(default=0, nullable=False)
    explanation: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
