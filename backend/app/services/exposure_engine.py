"""Critical public asset exposure analysis using spatial distance + road connectivity."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.asset_exposure import AssetExposure
from app.models.incident import Incident
from app.models.road_segment import RoadSegment


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _coord_key(lng: float, lat: float) -> tuple[float, float]:
    return (round(lng, 5), round(lat, 5))


def _build_connectivity_graph(roads: list[RoadSegment]) -> nx.Graph:
    g = nx.Graph()
    for seg in roads:
        coords = seg.geojson_coords
        if len(coords) < 2:
            continue
        for i in range(len(coords) - 1):
            u = _coord_key(coords[i][0], coords[i][1])
            v = _coord_key(coords[i + 1][0], coords[i + 1][1])
            if u != v:
                g.add_edge(u, v, road_id=seg.id)
    return g


def _nearest_road_for_point(
    lat: float,
    lng: float,
    roads: list[RoadSegment],
    max_dist_m: float = 250.0,
) -> Optional[RoadSegment]:
    best_road: Optional[RoadSegment] = None
    best_dist = float("inf")
    for seg in roads:
        if (
            seg.max_lat < lat - 0.003
            or seg.min_lat > lat + 0.003
            or seg.max_lng < lng - 0.003
            or seg.min_lng > lng + 0.003
        ):
            continue
        for pt in seg.geojson_coords:
            d = _haversine_meters(lat, lng, pt[1], pt[0])
            if d < best_dist:
                best_dist = d
                best_road = seg
    if best_dist <= max_dist_m:
        return best_road
    return None


def assess_all_asset_exposures(db: Session) -> list[AssetExposure]:
    """Evaluate exposure for all Wakad public assets distinguishing physical vs access-route risk."""
    now = datetime.now(timezone.utc)
    assets = db.scalars(select(Asset)).all()
    roads = db.scalars(select(RoadSegment)).all()
    incidents = db.scalars(
        select(Incident).where(Incident.verification_status.in_(["VERIFIED", "UNVERIFIED"]))
    ).all()

    road_by_id = {r.id: r for r in roads}
    graph = _build_connectivity_graph(roads)
    incident_road_ids = {inc.road_segment_id for inc in incidents if inc.road_segment_id is not None}

    results: list[AssetExposure] = []
    for asset in assets:
        nearest_road = _nearest_road_for_point(asset.latitude, asset.longitude, roads)

        # Find closest active incident
        closest_inc: Optional[Incident] = None
        closest_inc_dist = float("inf")
        for inc in incidents:
            d = _haversine_meters(asset.latitude, asset.longitude, inc.latitude, inc.longitude)
            if d < closest_inc_dist:
                closest_inc_dist = d
                closest_inc = inc

        # Check 1-hop connected access road segments around nearest road
        connected_road_ids: set = set()
        if nearest_road is not None:
            connected_road_ids.add(nearest_road.id)
            for pt in nearest_road.geojson_coords:
                node = _coord_key(pt[0], pt[1])
                if node in graph:
                    for nbr in graph.neighbors(node):
                        edge_data = graph.get_edge_data(node, nbr)
                        if edge_data and "road_id" in edge_data:
                            connected_road_ids.add(edge_data["road_id"])

        affected_access_roads = [
            road_by_id[rid]
            for rid in connected_road_ids
            if rid in road_by_id
            and (
                road_by_id[rid].accessibility_status in {"CLOSED", "RESTRICTED", "CAUTION"}
                or rid in incident_road_ids
            )
        ]

        # Classify exposure cleanly
        if (
            closest_inc is not None
            and closest_inc_dist <= 60.0
            and (
                closest_inc.verification_status == "VERIFIED"
                or closest_inc.severity in {"SEVERE", "SIGNIFICANT"}
            )
        ):
            category = "PHYSICALLY_AFFECTED"
            reason = (
                f"Active {closest_inc.verification_status.lower()} {closest_inc.severity.lower()} "
                f"incident ({closest_inc.incident_code}) located {closest_inc_dist:.1f} m from asset."
            )
        elif affected_access_roads or (closest_inc is not None and closest_inc_dist <= 250.0):
            category = "ACCESS_AT_RISK"
            road_names = [r.name or r.highway_type for r in affected_access_roads[:3]]
            if affected_access_roads:
                reason = (
                    f"{len(affected_access_roads)} connected access road segment(s) affected "
                    f"({', '.join(road_names)})."
                )
            else:
                reason = (
                    f"Incident ({closest_inc.incident_code}) within {closest_inc_dist:.1f} m "
                    "of facility access corridor."
                )
        else:
            category = "INSUFFICIENT_INFO"
            reason = "No recent flood observations within 250 m or connected access roads."

        asset.exposure_status = category
        exposure = AssetExposure(
            asset_id=asset.id,
            incident_id=closest_inc.id if closest_inc and closest_inc_dist <= 300.0 else None,
            nearest_road_segment_id=nearest_road.id if nearest_road else None,
            exposure_category=category,
            distance_to_incident_meters=(
                round(closest_inc_dist, 1) if closest_inc and closest_inc_dist < 5000.0 else None
            ),
            affected_access_roads_count=len(affected_access_roads),
            explanation={
                "reason": reason,
                "nearest_road_name": nearest_road.name if nearest_road else None,
                "nearest_road_status": nearest_road.accessibility_status if nearest_road else "UNKNOWN",
                "affected_access_road_names": [
                    r.name or r.highway_type for r in affected_access_roads[:5]
                ],
            },
            assessed_at=now,
        )
        db.add(exposure)
        results.append(exposure)

    db.commit()
    return results
