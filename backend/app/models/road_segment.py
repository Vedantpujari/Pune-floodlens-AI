"""Road segment model representing real OpenStreetMap highway geometries."""

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base, TimestampMixin
from app.db.types import SpatialGeometry


class RoadSegment(Base, TimestampMixin):
    """OpenStreetMap road segment within Wakad, Pimpri-Chinchwad."""

    __tablename__ = "road_segments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    osm_way_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    highway_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    surface: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    lanes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    oneway: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    maxspeed: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    length_meters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    accessibility_status: Mapped[str] = mapped_column(
        String(32), default="UNKNOWN", index=True, nullable=False
    )

    geometry: Mapped[Any] = mapped_column(SpatialGeometry("LINESTRING", srid=4326), nullable=False)
    geojson_coords: Mapped[list[list[float]]] = mapped_column(JSON, nullable=False)

    min_lat: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    min_lng: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    max_lat: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    max_lng: Mapped[float] = mapped_column(Float, index=True, nullable=False)

    data_source: Mapped[str] = mapped_column(
        String(128), default="OpenStreetMap Overpass API", nullable=False
    )
    source_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    raw_tags: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
