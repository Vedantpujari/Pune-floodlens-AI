"""Incident and citizen report creation, road snapping, aggregation, and verification logic."""

from __future__ import annotations

import math
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from shapely.geometry import LineString, Point
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models.incident import Incident
from app.models.report import Report
from app.models.road_segment import RoadSegment
from app.models.user import User
from app.schemas.incident import IncidentVerifyRequest
from app.schemas.report import ReportCreate
from app.services.audit_service import record_audit_log

ALLOWED_SEVERITIES = {"NO_WATERLOGGING", "MINOR", "SIGNIFICANT", "SEVERE", "UNKNOWN"}
ALLOWED_PRIORITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"}


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def find_nearest_road_segment(
    db: Session,
    latitude: float,
    longitude: float,
    search_deg: float = 0.0018,
) -> Optional[RoadSegment]:
    """Find the closest Wakad road segment within ~200m using bounding-box + Shapely distance."""
    candidates = db.scalars(
        select(RoadSegment).where(
            and_(
                RoadSegment.max_lat >= latitude - search_deg,
                RoadSegment.min_lat <= latitude + search_deg,
                RoadSegment.max_lng >= longitude - search_deg,
                RoadSegment.min_lng <= longitude + search_deg,
            )
        )
    ).all()

    if not candidates:
        return None

    pt = Point(longitude, latitude)
    best_segment: Optional[RoadSegment] = None
    best_dist = float("inf")

    for seg in candidates:
        line = seg.geometry if isinstance(seg.geometry, LineString) else LineString(seg.geojson_coords)
        dist = pt.distance(line)
        if dist < best_dist:
            best_dist = dist
            best_segment = seg

    if best_dist > 0.0014:
        return None
    return best_segment


def _severity_to_priority(severity: str) -> str:
    mapping = {
        "SEVERE": "HIGH",
        "SIGNIFICANT": "MEDIUM",
        "MINOR": "LOW",
        "NO_WATERLOGGING": "LOW",
        "UNKNOWN": "UNKNOWN",
    }
    return mapping.get(severity, "UNKNOWN")


def _generate_tracking_code(now: datetime) -> str:
    token = secrets.token_hex(2).upper()
    return f"FL-WKD-{now.strftime('%Y%m%d')}-{token}"


def _generate_incident_code() -> str:
    token = secrets.token_hex(3).upper()
    return f"INC-WKD-{token}"


def create_report_and_link_incident(
    db: Session,
    payload: ReportCreate,
    actor: Optional[User] = None,
) -> Report:
    """Persist a citizen waterlogging report and link or open a database incident."""
    now = datetime.now(timezone.utc)
    observed_at = payload.observed_at or now
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=timezone.utc)

    nearest_road = find_nearest_road_segment(db, payload.latitude, payload.longitude)
    point = Point(payload.longitude, payload.latitude)

    nearby_cutoff = observed_at - timedelta(hours=6)
    candidate_incidents = db.scalars(
        select(Incident).where(
            and_(
                Incident.verification_status.in_(["UNVERIFIED", "VERIFIED"]),
                Incident.last_observed_at >= nearby_cutoff,
                Incident.is_demo == payload.is_demo,
                Incident.latitude.between(payload.latitude - 0.001, payload.latitude + 0.001),
                Incident.longitude.between(payload.longitude - 0.001, payload.longitude + 0.001),
            )
        )
    ).all()

    linked_incident: Optional[Incident] = None
    for inc in candidate_incidents:
        if _haversine_meters(payload.latitude, payload.longitude, inc.latitude, inc.longitude) <= 75.0:
            linked_incident = inc
            break

    if linked_incident is None:
        linked_incident = Incident(
            incident_code=_generate_incident_code(),
            title=payload.title,
            description=payload.description,
            severity=payload.reported_severity.value,
            verification_status="UNVERIFIED",
            priority_level=_severity_to_priority(payload.reported_severity.value),
            latitude=payload.latitude,
            longitude=payload.longitude,
            geometry=point,
            locality=payload.locality,
            road_segment_id=nearest_road.id if nearest_road else None,
            report_count=1,
            first_observed_at=observed_at,
            last_observed_at=observed_at,
            data_source="Citizen Report (DEMO)" if payload.is_demo else "Citizen Report",
            is_demo=payload.is_demo,
        )
        db.add(linked_incident)
        db.flush()
    else:
        linked_incident.report_count += 1
        existing_last = (
            linked_incident.last_observed_at.replace(tzinfo=timezone.utc)
            if linked_incident.last_observed_at.tzinfo is None
            else linked_incident.last_observed_at
        )
        if observed_at > existing_last:
            linked_incident.last_observed_at = observed_at
        if payload.reported_severity.value == "SEVERE":
            linked_incident.severity = "SEVERE"
            linked_incident.priority_level = "HIGH"

    report = Report(
        tracking_code=_generate_tracking_code(now),
        title=payload.title,
        description=payload.description,
        reported_severity=payload.reported_severity.value,
        latitude=payload.latitude,
        longitude=payload.longitude,
        geometry=point,
        locality=payload.locality,
        road_segment_id=nearest_road.id if nearest_road else None,
        incident_id=linked_incident.id,
        user_id=actor.id if actor else None,
        observed_at=observed_at,
        verification_status="UNVERIFIED",
        reporter_label=payload.reporter_label or (actor.full_name if actor else None),
        data_source="Citizen Submission (DEMO)" if payload.is_demo else "Citizen Submission",
        is_demo=payload.is_demo,
    )
    db.add(report)
    db.flush()

    record_audit_log(
        db,
        action="REPORT_SUBMIT",
        entity_type="report",
        entity_id=str(report.id),
        actor=actor,
        details={
            "tracking_code": report.tracking_code,
            "incident_id": str(linked_incident.id),
            "severity": report.reported_severity,
            "is_demo": report.is_demo,
        },
    )

    db.commit()
    db.refresh(report)
    return report


def verify_incident(
    db: Session,
    incident_id: UUID,
    payload: IncidentVerifyRequest,
    actor: User,
) -> tuple[Incident, Optional[str]]:
    """Verify, resolve, mark stale, or reject an incident and update linked road status."""
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    if payload.severity and payload.severity not in ALLOWED_SEVERITIES:
        raise HTTPException(status_code=422, detail="Invalid severity value")
    if payload.priority_level and payload.priority_level not in ALLOWED_PRIORITIES:
        raise HTTPException(status_code=422, detail="Invalid priority_level value")

    previous_status = incident.verification_status
    incident.verification_status = payload.verification_status.value
    incident.verified_at = datetime.now(timezone.utc)
    incident.verified_by_id = actor.id
    if payload.verification_notes is not None:
        incident.verification_notes = payload.verification_notes
    if payload.severity:
        incident.severity = payload.severity
    if payload.priority_level:
        incident.priority_level = payload.priority_level

    # Propagate verification status to attached reports
    report_rows = db.scalars(select(Report).where(Report.incident_id == incident.id)).all()
    mapped_report_status = (
        "VERIFIED"
        if payload.verification_status.value in {"VERIFIED", "RESOLVED"}
        else payload.verification_status.value
    )
    for rep in report_rows:
        rep.verification_status = mapped_report_status

    road_name: Optional[str] = None
    if incident.road_segment_id is not None:
        road = db.get(RoadSegment, incident.road_segment_id)
        if road is not None:
            road_name = road.name
            if payload.road_accessibility_status is not None:
                road.accessibility_status = payload.road_accessibility_status.value

    record_audit_log(
        db,
        action="INCIDENT_VERIFY",
        entity_type="incident",
        entity_id=str(incident.id),
        actor=actor,
        details={
            "incident_code": incident.incident_code,
            "previous_status": previous_status,
            "new_status": incident.verification_status,
            "severity": incident.severity,
            "priority_level": incident.priority_level,
            "road_accessibility_status": (
                payload.road_accessibility_status.value
                if payload.road_accessibility_status
                else None
            ),
        },
    )

    db.commit()
    db.refresh(incident)
    return incident, road_name
