"""Geospatial endpoints serving real Wakad road network and public assets."""

import gzip
import hashlib
import json
import math
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session, load_only

from app.db.session import get_db
from app.models.asset import Asset
from app.models.asset_exposure import AssetExposure
from app.models.road_segment import RoadSegment
from app.schemas.risk import AssetExposureOut, NearbyAssetOut
from app.schemas.geo import (
    AssetFeature,
    AssetFeatureCollection,
    AssetProperties,
    FeatureCollectionMetadata,
    GeoJSONGeometry,
    RoadFeature,
    RoadFeatureCollection,
    RoadProperties,
)

router = APIRouter(prefix="/geo", tags=["Geospatial"])

_ROADS_CACHE: dict[str, Any] = {
    "key": None,
    "raw_bytes": None,
    "gzip_bytes": None,
    "etag": None,
}


def _parse_bbox(bbox: Optional[str]) -> Optional[tuple[float, float, float, float]]:
    if not bbox:
        return None
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise HTTPException(status_code=422, detail="bbox must be 'west,south,east,north'")
    try:
        west, south, east, north = (float(p) for p in parts)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="bbox coordinates must be numeric") from exc
    if west >= east or south >= north:
        raise HTTPException(status_code=422, detail="Invalid bbox bounds")
    return west, south, east, north


@router.get("/roads")
def get_roads(
    request: Request,
    bbox: Optional[str] = Query(default=None, description="Optional west,south,east,north bounds"),
    highway_type: Optional[str] = Query(default=None),
    accessibility_status: Optional[str] = Query(default=None),
    limit: int = Query(default=3000, ge=1, le=10000),
    db: Session = Depends(get_db),
) -> Response:
    """Return Wakad road network geometries as a cached, gzip-ready GeoJSON FeatureCollection."""
    is_unfiltered = bbox is None and highway_type is None and accessibility_status is None
    if is_unfiltered:
        total_count = db.scalar(select(func.count(RoadSegment.id))) or 0
        latest_update = db.scalar(select(func.max(RoadSegment.updated_at)))
        restricted_count = (
            db.scalar(
                select(func.count(RoadSegment.id)).where(
                    RoadSegment.accessibility_status != "UNKNOWN"
                )
            )
            or 0
        )
        cache_key = (total_count, latest_update.isoformat() if latest_update else "", restricted_count, limit)
        if _ROADS_CACHE["key"] == cache_key and _ROADS_CACHE["raw_bytes"] is not None:
            etag = _ROADS_CACHE["etag"]
            if request.headers.get("if-none-match") == etag:
                return Response(status_code=304, headers={"ETag": etag})
            if "gzip" in request.headers.get("accept-encoding", "").lower():
                return Response(
                    content=_ROADS_CACHE["gzip_bytes"],
                    media_type="application/json",
                    headers={
                        "Content-Encoding": "gzip",
                        "ETag": etag,
                        "Cache-Control": "public, max-age=30",
                    },
                )
            return Response(
                content=_ROADS_CACHE["raw_bytes"],
                media_type="application/json",
                headers={"ETag": etag, "Cache-Control": "public, max-age=30"},
            )

    filters = []
    parsed_bbox = _parse_bbox(bbox)
    if parsed_bbox:
        west, south, east, north = parsed_bbox
        filters.extend(
            [
                RoadSegment.max_lng >= west,
                RoadSegment.min_lng <= east,
                RoadSegment.max_lat >= south,
                RoadSegment.min_lat <= north,
            ]
        )
    if highway_type:
        filters.append(RoadSegment.highway_type == highway_type)
    if accessibility_status:
        filters.append(RoadSegment.accessibility_status == accessibility_status)

    where_clause = and_(*filters) if filters else True
    if not is_unfiltered:
        total_count = db.scalar(select(func.count(RoadSegment.id)).where(where_clause)) or 0
    latest_source_update = db.scalar(select(func.max(RoadSegment.source_updated_at)).where(where_clause))

    rows = db.scalars(
        select(RoadSegment)
        .options(
            load_only(
                RoadSegment.id,
                RoadSegment.osm_way_id,
                RoadSegment.name,
                RoadSegment.highway_type,
                RoadSegment.surface,
                RoadSegment.lanes,
                RoadSegment.oneway,
                RoadSegment.maxspeed,
                RoadSegment.length_meters,
                RoadSegment.accessibility_status,
                RoadSegment.geojson_coords,
                RoadSegment.data_source,
                RoadSegment.source_updated_at,
            )
        )
        .where(where_clause)
        .order_by(RoadSegment.highway_type, RoadSegment.name)
        .limit(limit)
    ).all()

    features = [
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": row.geojson_coords},
            "properties": {
                "id": str(row.id),
                "osm_way_id": row.osm_way_id,
                "name": row.name,
                "highway_type": row.highway_type,
                "surface": row.surface,
                "lanes": row.lanes,
                "oneway": row.oneway,
                "maxspeed": row.maxspeed,
                "length_meters": row.length_meters,
                "accessibility_status": row.accessibility_status,
                "data_source": row.data_source,
                "source_updated_at": row.source_updated_at.isoformat() if row.source_updated_at else None,
            },
        }
        for row in rows
    ]

    payload = {
        "type": "FeatureCollection",
        "metadata": {
            "source": "OpenStreetMap Overpass API",
            "attribution": "Map data (c) OpenStreetMap contributors (ODbL)",
            "last_updated": latest_source_update.isoformat() if latest_source_update else None,
            "total_count": total_count,
            "returned_count": len(features),
        },
        "features": features,
    }

    if is_unfiltered:
        raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        gz_bytes = gzip.compress(raw_bytes, compresslevel=6)
        etag = f'"{hashlib.md5(raw_bytes).hexdigest()}"'
        _ROADS_CACHE.update(
            {"key": cache_key, "raw_bytes": raw_bytes, "gzip_bytes": gz_bytes, "etag": etag}
        )
        if "gzip" in request.headers.get("accept-encoding", "").lower():
            return Response(
                content=gz_bytes,
                media_type="application/json",
                headers={
                    "Content-Encoding": "gzip",
                    "ETag": etag,
                    "Cache-Control": "public, max-age=30",
                },
            )
        return Response(
            content=raw_bytes,
            media_type="application/json",
            headers={"ETag": etag, "Cache-Control": "public, max-age=30"},
        )

    return JSONResponse(content=payload, headers={"Cache-Control": "no-cache"})


@router.get("/assets", response_model=AssetFeatureCollection)
def get_assets(
    bbox: Optional[str] = Query(default=None, description="Optional west,south,east,north bounds"),
    category: Optional[str] = Query(default=None),
    limit: int = Query(default=500, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> AssetFeatureCollection:
    """Return publicly mapped Wakad critical infrastructure assets as GeoJSON."""
    filters = []
    parsed_bbox = _parse_bbox(bbox)
    if parsed_bbox:
        west, south, east, north = parsed_bbox
        filters.extend(
            [
                Asset.longitude.between(west, east),
                Asset.latitude.between(south, north),
            ]
        )
    if category:
        filters.append(Asset.category == category)

    where_clause = and_(*filters) if filters else True
    total_count = db.scalar(select(func.count(Asset.id)).where(where_clause)) or 0
    latest_update = db.scalar(select(func.max(Asset.source_updated_at)).where(where_clause))

    rows = db.scalars(
        select(Asset)
        .where(where_clause)
        .order_by(Asset.category, Asset.name)
        .limit(limit)
    ).all()

    features = [
        AssetFeature(
            geometry=GeoJSONGeometry(type="Point", coordinates=[row.longitude, row.latitude]),
            properties=AssetProperties(
                id=row.id,
                osm_id=row.osm_id,
                osm_type=row.osm_type,
                name=row.name,
                category=row.category,
                address=row.address,
                exposure_status=row.exposure_status,
                data_source=row.data_source,
                source_updated_at=row.source_updated_at,
            ),
        )
        for row in rows
    ]

    return AssetFeatureCollection(
        metadata=FeatureCollectionMetadata(
            source="OpenStreetMap Overpass API",
            attribution="Map data (c) OpenStreetMap contributors (ODbL)",
            last_updated=latest_update,
            total_count=total_count,
            returned_count=len(features),
        ),
        features=features,
    )


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


@router.get("/nearby-assets", response_model=list[NearbyAssetOut])
def get_nearby_assets(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lng: float = Query(..., ge=-180.0, le=180.0),
    radius_meters: float = Query(default=500.0, ge=50.0, le=5000.0),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> list[NearbyAssetOut]:
    """Find publicly mapped Wakad facilities within radius_meters of coordinates."""
    stmt = select(Asset)
    if category:
        stmt = stmt.where(Asset.category == category)
    rows = db.scalars(stmt).all()

    nearby: list[NearbyAssetOut] = []
    for asset in rows:
        dist = _haversine_meters(lat, lng, asset.latitude, asset.longitude)
        if dist <= radius_meters:
            nearby.append(
                NearbyAssetOut(
                    id=asset.id,
                    name=asset.name,
                    category=asset.category,
                    address=asset.address,
                    latitude=asset.latitude,
                    longitude=asset.longitude,
                    distance_meters=round(dist, 1),
                    exposure_status=asset.exposure_status,
                )
            )
    nearby.sort(key=lambda a: a.distance_meters)
    return nearby


@router.get("/asset-exposures", response_model=list[AssetExposureOut])
def get_asset_exposures(
    exposure_category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> list[AssetExposureOut]:
    """Return latest assessed physical vs road-access exposure status for Wakad assets."""
    rows = db.execute(
        select(AssetExposure, Asset)
        .join(Asset, AssetExposure.asset_id == Asset.id)
        .order_by(desc(AssetExposure.assessed_at))
    ).all()

    seen = set()
    latest: list[AssetExposureOut] = []
    for exp, asset in rows:
        if asset.id in seen:
            continue
        seen.add(asset.id)
        if exposure_category and exp.exposure_category != exposure_category:
            continue
        latest.append(
            AssetExposureOut(
                id=exp.id,
                asset_id=asset.id,
                asset_name=asset.name,
                asset_category=asset.category,
                latitude=asset.latitude,
                longitude=asset.longitude,
                exposure_category=exp.exposure_category,
                distance_to_incident_meters=exp.distance_to_incident_meters,
                affected_access_roads_count=exp.affected_access_roads_count,
                explanation=exp.explanation,
                assessed_at=exp.assessed_at,
            )
        )

    rank = {"PHYSICALLY_AFFECTED": 0, "ACCESS_AT_RISK": 1, "INSUFFICIENT_INFO": 2}
    latest.sort(key=lambda x: (rank.get(x.exposure_category, 9), x.asset_name))
    return latest
