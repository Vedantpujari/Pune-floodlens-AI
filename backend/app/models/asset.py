"""Critical public asset model sourced from OpenStreetMap."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, BigInteger, DateTime, Float, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin
from app.db.types import SpatialGeometry


class Asset(Base, TimestampMixin):
    """Publicly mapped civic infrastructure (hospitals, schools, fire stations, etc.)."""

    __tablename__ = "assets"
    __table_args__ = (UniqueConstraint("osm_type", "osm_id", name="uq_assets_osm_type_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    osm_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True, nullable=True)
    osm_type: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    latitude: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    geometry: Mapped[Any] = mapped_column(SpatialGeometry("POINT", srid=4326), nullable=False)

    exposure_status: Mapped[str] = mapped_column(
        String(32), default="INSUFFICIENT_INFO", index=True, nullable=False
    )
    data_source: Mapped[str] = mapped_column(
        String(128), default="OpenStreetMap Overpass API", nullable=False
    )
    source_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    raw_tags: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
