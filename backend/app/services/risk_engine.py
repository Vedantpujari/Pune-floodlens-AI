"""Transparent rule-based street-level flood risk engine.

Missing observations or environmental layers are explicitly marked UNKNOWN — never SAFE.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.asset import Asset
from app.models.incident import Incident
from app.models.risk_assessment import RiskAssessment
from app.models.road_segment import RoadSegment

MODEL_VERSION = "floodlens-rule-risk-v1.0"


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _segment_midpoint(seg: RoadSegment) -> tuple[float, float]:
    coords = seg.geojson_coords
    mid = coords[len(coords) // 2]
    return float(mid[1]), float(mid[0])


def assess_road_segment(
    db: Session,
    segment: RoadSegment,
    active_incidents: list[Incident],
    all_assets: list[Asset],
    now: Optional[datetime] = None,
) -> RiskAssessment:
    """Compute and persist a transparent rule-based risk assessment for a single RoadSegment."""
    now = now or datetime.now(timezone.utc)
    mid_lat, mid_lng = _segment_midpoint(segment)

    # Find linked or nearest active incident within 120m
    matched_incident: Optional[Incident] = None
    best_dist = float("inf")
    for inc in active_incidents:
        if inc.road_segment_id == segment.id:
            matched_incident = inc
            best_dist = 0.0
            break
        d = _haversine_meters(mid_lat, mid_lng, inc.latitude, inc.longitude)
        if d <= 120.0 and d < best_dist:
            best_dist = d
            matched_incident = inc

    nearby_assets = [
        a
        for a in all_assets
        if _haversine_meters(mid_lat, mid_lng, a.latitude, a.longitude) <= 250.0
    ]

    # If no observation and road accessibility is UNKNOWN -> represent as UNKNOWN, not SAFE
    if matched_incident is None and segment.accessibility_status == "UNKNOWN":
        factors = {
            "waterlogging_severity": {"status": "UNKNOWN", "points": None, "detail": "No active waterlogging observation on segment"},
            "observation_freshness": {"status": "UNKNOWN", "points": None, "detail": "No recent field or citizen timestamp"},
            "road_accessibility": {"status": "UNKNOWN", "points": None, "detail": "Road accessibility not yet field-confirmed"},
            "critical_infrastructure_exposure": {
                "status": f"{len(nearby_assets)} mapped OSM facilities within 250m",
                "points": 0,
                "nearby_asset_names": [a.name for a in nearby_assets[:5]],
            },
            "rainfall_context": {"status": "UNKNOWN", "points": None, "detail": "IMD live rainfall feed not connected"},
            "elevation_context": {"status": "UNKNOWN", "points": None, "detail": "DEM / Bhuvan elevation layer not loaded"},
        }
        assessment = RiskAssessment(
            road_segment_id=segment.id,
            incident_id=None,
            risk_score=None,
            priority_category="UNKNOWN",
            evidence_quality="INSUFFICIENT_EVIDENCE",
            contributing_factors=factors,
            model_version=MODEL_VERSION,
            last_observation_at=None,
        )
        db.add(assessment)
        return assessment

    score = 0.0
    last_obs: Optional[datetime] = None

    # Factor 1: Waterlogging severity
    if matched_incident is not None:
        is_verified = matched_incident.verification_status == "VERIFIED"
        sev_points_map = (
            {"SEVERE": 40, "SIGNIFICANT": 30, "MINOR": 16, "NO_WATERLOGGING": 0, "UNKNOWN": 12}
            if is_verified
            else {"SEVERE": 26, "SIGNIFICANT": 18, "MINOR": 10, "NO_WATERLOGGING": 0, "UNKNOWN": 8}
        )
        sev_pts = sev_points_map.get(matched_incident.severity, 8)
        score += sev_pts
        sev_factor = {
            "status": f"{matched_incident.verification_status} {matched_incident.severity}",
            "points": sev_pts,
            "incident_code": matched_incident.incident_code,
        }
        last_obs = _ensure_utc(matched_incident.last_observed_at)
        age_hours = max(0.0, (now - last_obs).total_seconds() / 3600.0)
        if age_hours <= 2.0:
            fresh_pts = 15
            fresh_status = f"FRESH ({age_hours:.1f}h ago)"
        elif age_hours <= 12.0:
            fresh_pts = 10
            fresh_status = f"RECENT ({age_hours:.1f}h ago)"
        elif age_hours <= 24.0:
            fresh_pts = 4
            fresh_status = f"AGING ({age_hours:.1f}h ago)"
        else:
            fresh_pts = 0
            fresh_status = f"STALE ({age_hours:.1f}h ago)"
        score += fresh_pts
        fresh_factor = {"status": fresh_status, "points": fresh_pts}
    else:
        sev_factor = {"status": "UNKNOWN", "points": 0, "detail": "No active incident linked"}
        fresh_factor = {"status": "UNKNOWN", "points": 0, "detail": "Road status updated without incident"}

    # Factor 3: Road accessibility
    acc_map = {"CLOSED": 25, "RESTRICTED": 18, "CAUTION": 10, "OPEN": 0, "UNKNOWN": 0}
    acc_pts = acc_map.get(segment.accessibility_status, 0)
    score += acc_pts
    acc_factor = {"status": segment.accessibility_status, "points": acc_pts}

    # Factor 4: Critical infrastructure exposure
    if len(nearby_assets) >= 3:
        infra_pts = 15
    elif len(nearby_assets) >= 1:
        infra_pts = 10
    else:
        infra_pts = 0
    score += infra_pts
    infra_factor = {
        "status": f"{len(nearby_assets)} mapped OSM facilities within 250m",
        "points": infra_pts,
        "nearby_asset_names": [a.name for a in nearby_assets[:5]],
    }

    factors: dict[str, Any] = {
        "waterlogging_severity": sev_factor,
        "observation_freshness": fresh_factor,
        "road_accessibility": acc_factor,
        "critical_infrastructure_exposure": infra_factor,
        "rainfall_context": {"status": "UNKNOWN", "points": None, "detail": "IMD live rainfall feed not connected"},
        "elevation_context": {"status": "UNKNOWN", "points": None, "detail": "DEM / Bhuvan elevation layer not loaded"},
    }

    final_score = round(min(100.0, score), 1)
    if final_score >= 75.0:
        priority = "CRITICAL"
    elif final_score >= 50.0:
        priority = "HIGH"
    elif final_score >= 25.0:
        priority = "MEDIUM"
    else:
        priority = "LOW"

    if matched_incident and matched_incident.verification_status == "VERIFIED":
        evidence_quality = "HIGH" if fresh_factor["points"] >= 10 else "MODERATE"
    elif matched_incident:
        evidence_quality = "MODERATE" if fresh_factor["points"] >= 10 else "LOW"
    else:
        evidence_quality = "LOW"

    assessment = RiskAssessment(
        road_segment_id=segment.id,
        incident_id=matched_incident.id if matched_incident else None,
        risk_score=final_score,
        priority_category=priority,
        evidence_quality=evidence_quality,
        contributing_factors=factors,
        model_version=MODEL_VERSION,
        last_observation_at=last_obs,
    )
    db.add(assessment)
    return assessment


def run_wakad_risk_assessment(
    db: Session,
    road_segment_id: Optional[UUID] = None,
) -> list[RiskAssessment]:
    """Assess either a specific RoadSegment or all incident-linked/restricted Wakad segments."""
    now = datetime.now(timezone.utc)
    active_incidents = db.scalars(
        select(Incident).where(Incident.verification_status.in_(["VERIFIED", "UNVERIFIED"]))
    ).all()
    all_assets = db.scalars(select(Asset)).all()

    if road_segment_id is not None:
        seg = db.get(RoadSegment, road_segment_id)
        if seg is None:
            return []
        target_segments = [seg]
    else:
        target_ids: set[UUID] = {
            inc.road_segment_id for inc in active_incidents if inc.road_segment_id is not None
        }
        all_roads = db.scalars(select(RoadSegment)).all()
        target_segments = []
        for seg in all_roads:
            if seg.id in target_ids or seg.accessibility_status != "UNKNOWN":
                target_segments.append(seg)
                continue
            mid_lat, mid_lng = _segment_midpoint(seg)
            if any(_haversine_meters(mid_lat, mid_lng, inc.latitude, inc.longitude) <= 120.0 for inc in active_incidents):
                target_segments.append(seg)

        # Also assess up to 5 major primary/secondary sample corridors as UNKNOWN if empty
        # so the priority list transparently reflects missing baseline observations.
        if not target_segments:
            target_segments = [
                r for r in all_roads if r.highway_type in {"primary", "secondary"}
            ][:10]

    created: list[RiskAssessment] = []
    for seg in target_segments:
        created.append(assess_road_segment(db, seg, active_incidents, all_assets, now=now))
    db.commit()
    return created
