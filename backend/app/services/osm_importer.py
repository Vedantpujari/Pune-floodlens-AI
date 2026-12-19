"""OpenStreetMap GeoJSON importer for Wakad road segments and civic assets."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shapely.geometry import LineString, Point
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.road_segment import RoadSegment

logger = logging.getLogger(__name__)


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def import_wakad_roads(db: Session, geojson_path: Path) -> dict[str, int]:
    """Idempotently import Wakad road segments from a normalized GeoJSON file."""
    if not geojson_path.exists():
        raise FileNotFoundError(f"Roads GeoJSON file not found: {geojson_path}")

    payload: dict[str, Any] = json.loads(geojson_path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    existing_map = {
        row.osm_way_id: row
        for row in db.scalars(select(RoadSegment)).all()
    }

    inserted = 0
    updated = 0

    for feat in features:
        geom_data = feat.get("geometry") or {}
        props = feat.get("properties") or {}
        coords = geom_data.get("coordinates") or []
        if geom_data.get("type") != "LineString" or len(coords) < 2:
            continue

        osm_way_id = int(props["osm_way_id"])
        line = LineString(coords)
        lngs = [pt[0] for pt in coords]
        lats = [pt[1] for pt in coords]
        source_dt = _parse_dt(props.get("source_updated_at")) or datetime.now(timezone.utc)

        existing = existing_map.get(osm_way_id)
        if existing is None:
            segment = RoadSegment(
                osm_way_id=osm_way_id,
                name=props.get("name"),
                highway_type=props.get("highway_type", "unclassified"),
                surface=props.get("surface"),
                lanes=props.get("lanes"),
                oneway=bool(props.get("oneway", False)),
                maxspeed=props.get("maxspeed"),
                length_meters=props.get("length_meters"),
                accessibility_status="UNKNOWN",
                geometry=line,
                geojson_coords=coords,
                min_lat=min(lats),
                min_lng=min(lngs),
                max_lat=max(lats),
                max_lng=max(lngs),
                data_source=props.get("data_source", "OpenStreetMap Overpass API"),
                source_updated_at=source_dt,
                raw_tags=props.get("raw_tags"),
            )
            db.add(segment)
            existing_map[osm_way_id] = segment
            inserted += 1
        else:
            existing.name = props.get("name")
            existing.highway_type = props.get("highway_type", existing.highway_type)
            existing.surface = props.get("surface")
            existing.lanes = props.get("lanes")
            existing.oneway = bool(props.get("oneway", False))
            existing.maxspeed = props.get("maxspeed")
            existing.length_meters = props.get("length_meters")
            existing.geometry = line
            existing.geojson_coords = coords
            existing.min_lat = min(lats)
            existing.min_lng = min(lngs)
            existing.max_lat = max(lats)
            existing.max_lng = max(lngs)
            existing.source_updated_at = source_dt
            existing.raw_tags = props.get("raw_tags")
            updated += 1

    db.commit()
    logger.info("OSM roads import complete: inserted=%d updated=%d", inserted, updated)
    return {"inserted": inserted, "updated": updated, "total_in_file": len(features)}


def import_wakad_assets(db: Session, geojson_path: Path) -> dict[str, int]:
    """Idempotently import Wakad public infrastructure assets from a GeoJSON file."""
    if not geojson_path.exists():
        raise FileNotFoundError(f"Assets GeoJSON file not found: {geojson_path}")

    payload: dict[str, Any] = json.loads(geojson_path.read_text(encoding="utf-8"))
    features = payload.get("features", [])
    existing_map = {
        (row.osm_type, row.osm_id): row
        for row in db.scalars(select(Asset)).all()
        if row.osm_type and row.osm_id is not None
    }

    inserted = 0
    updated = 0

    for feat in features:
        geom_data = feat.get("geometry") or {}
        props = feat.get("properties") or {}
        coords = geom_data.get("coordinates") or []
        if geom_data.get("type") != "Point" or len(coords) != 2:
            continue

        lng, lat = float(coords[0]), float(coords[1])
        osm_type = props.get("osm_type")
        osm_id = props.get("osm_id")
        point = Point(lng, lat)
        source_dt = _parse_dt(props.get("source_updated_at")) or datetime.now(timezone.utc)

        key = (osm_type, osm_id)
        existing = existing_map.get(key) if osm_type and osm_id is not None else None
        if existing is None:
            asset = Asset(
                osm_id=osm_id,
                osm_type=osm_type,
                name=props.get("name", "Unnamed Facility"),
                category=props.get("category", "civic_facility"),
                address=props.get("address"),
                latitude=lat,
                longitude=lng,
                geometry=point,
                exposure_status="INSUFFICIENT_INFO",
                data_source=props.get("data_source", "OpenStreetMap Overpass API"),
                source_updated_at=source_dt,
                raw_tags=props.get("raw_tags"),
            )
            db.add(asset)
            if osm_type and osm_id is not None:
                existing_map[key] = asset
            inserted += 1
        else:
            existing.name = props.get("name", existing.name)
            existing.category = props.get("category", existing.category)
            existing.address = props.get("address")
            existing.latitude = lat
            existing.longitude = lng
            existing.geometry = point
            existing.source_updated_at = source_dt
            existing.raw_tags = props.get("raw_tags")
            updated += 1

    db.commit()
    logger.info("OSM assets import complete: inserted=%d updated=%d", inserted, updated)
    return {"inserted": inserted, "updated": updated, "total_in_file": len(features)}
