"""Incident listing, detail, and RBAC verification API endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.models.incident import Incident
from app.models.road_segment import RoadSegment
from app.models.user import User
from app.schemas.incident import IncidentListResponse, IncidentOut, IncidentVerifyRequest
from app.services.incident_service import verify_incident

router = APIRouter(prefix="/incidents", tags=["Incidents"])


def _to_incident_out(incident: Incident, road_name: Optional[str]) -> IncidentOut:
    return IncidentOut(
        id=incident.id,
        incident_code=incident.incident_code,
        title=incident.title,
        description=incident.description,
        severity=incident.severity,
        verification_status=incident.verification_status,
        priority_level=incident.priority_level,
        latitude=incident.latitude,
        longitude=incident.longitude,
        locality=incident.locality,
        road_segment_id=incident.road_segment_id,
        road_name=road_name,
        report_count=incident.report_count,
        first_observed_at=incident.first_observed_at,
        last_observed_at=incident.last_observed_at,
        verified_at=incident.verified_at,
        verified_by_id=incident.verified_by_id,
        verification_notes=incident.verification_notes,
        data_source=incident.data_source,
        is_demo=incident.is_demo,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
    )


@router.get("", response_model=IncidentListResponse)
def list_incidents(
    verification_status: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    priority_level: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> IncidentListResponse:
    """List database-backed waterlogging incidents with optional status/severity filters."""
    filters = []
    if verification_status:
        filters.append(Incident.verification_status == verification_status)
    if severity:
        filters.append(Incident.severity == severity)
    if priority_level:
        filters.append(Incident.priority_level == priority_level)

    where_clause = and_(*filters) if filters else True
    total = db.scalar(select(func.count(Incident.id)).where(where_clause)) or 0

    stmt = (
        select(Incident, RoadSegment.name)
        .outerjoin(RoadSegment, Incident.road_segment_id == RoadSegment.id)
        .where(where_clause)
        .order_by(desc(Incident.last_observed_at), desc(Incident.created_at))
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(stmt).all()

    return IncidentListResponse(
        items=[_to_incident_out(inc, road_name) for inc, road_name in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: UUID, db: Session = Depends(get_db)) -> IncidentOut:
    """Retrieve a single incident and its snapped road name."""
    row = db.execute(
        select(Incident, RoadSegment.name)
        .outerjoin(RoadSegment, Incident.road_segment_id == RoadSegment.id)
        .where(Incident.id == incident_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    inc, road_name = row
    return _to_incident_out(inc, road_name)


@router.post("/{incident_id}/verify", response_model=IncidentOut)
def verify_incident_endpoint(
    incident_id: UUID,
    payload: IncidentVerifyRequest,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> IncidentOut:
    """Verify, resolve, or reject an incident and optionally update road accessibility (ADMIN / FIELD_WORKER)."""
    incident, road_name = verify_incident(db, incident_id, payload, actor)
    return _to_incident_out(incident, road_name)
