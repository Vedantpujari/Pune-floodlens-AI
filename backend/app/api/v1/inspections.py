"""Field inspection management API endpoints (ADMIN & FIELD_WORKER)."""

import secrets
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.security import UserRole, require_roles
from app.db.session import get_db
from app.models.incident import Incident
from app.models.inspection import Inspection
from app.models.report import Report
from app.models.road_segment import RoadSegment
from app.models.user import User
from app.schemas.inspection import InspectionCreate, InspectionOut, InspectionStatus, InspectionUpdate
from app.services.audit_service import record_audit_log
from app.services.storage import resolve_storage_path, sanitize_and_store_image

router = APIRouter(prefix="/inspections", tags=["Field Inspections"])


def _serialize_inspection(
    db: Session,
    insp: Inspection,
) -> InspectionOut:
    inc = db.get(Incident, insp.incident_id)
    road = db.get(RoadSegment, insp.road_segment_id) if insp.road_segment_id else None
    assignee = db.get(User, insp.assigned_to_id) if insp.assigned_to_id else None
    return InspectionOut(
        id=insp.id,
        inspection_code=insp.inspection_code,
        incident_id=insp.incident_id,
        incident_code=inc.incident_code if inc else None,
        incident_title=inc.title if inc else None,
        incident_latitude=inc.latitude if inc else None,
        incident_longitude=inc.longitude if inc else None,
        road_segment_id=insp.road_segment_id,
        road_name=road.name if road else None,
        assigned_to_id=insp.assigned_to_id,
        assigned_to_name=assignee.full_name if assignee else None,
        assigned_by_id=insp.assigned_by_id,
        status=insp.status,
        priority=insp.priority,
        inspection_notes=insp.inspection_notes,
        outcome_verification_status=insp.outcome_verification_status,
        outcome_road_accessibility=insp.outcome_road_accessibility,
        evidence_url=(
            f"/api/v1/inspections/{insp.id}/evidence" if insp.evidence_storage_key else None
        ),
        assigned_at=insp.assigned_at,
        started_at=insp.started_at,
        completed_at=insp.completed_at,
        created_at=insp.created_at,
        updated_at=insp.updated_at,
    )


@router.post("", response_model=InspectionOut, status_code=status.HTTP_201_CREATED)
def assign_inspection(
    payload: InspectionCreate,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InspectionOut:
    """Assign a field inspection task for an incident (ADMIN only)."""
    incident = db.get(Incident, payload.incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    if payload.assigned_to_id is not None:
        worker = db.get(User, payload.assigned_to_id)
        if worker is None or worker.role not in {UserRole.FIELD_WORKER.value, UserRole.ADMIN.value}:
            raise HTTPException(
                status_code=422,
                detail="assigned_to_id must belong to an active FIELD_WORKER or ADMIN.",
            )

    code = f"INSP-WKD-{secrets.token_hex(3).upper()}"
    insp = Inspection(
        inspection_code=code,
        incident_id=incident.id,
        road_segment_id=incident.road_segment_id,
        assigned_to_id=payload.assigned_to_id,
        assigned_by_id=admin.id,
        status=InspectionStatus.ASSIGNED.value,
        priority=payload.priority,
        inspection_notes=payload.inspection_notes,
    )
    db.add(insp)
    db.flush()

    record_audit_log(
        db,
        action="INSPECTION_ASSIGN",
        entity_type="inspection",
        entity_id=str(insp.id),
        actor=admin,
        details={
            "inspection_code": code,
            "incident_id": str(incident.id),
            "assigned_to_id": str(payload.assigned_to_id) if payload.assigned_to_id else None,
        },
    )
    db.commit()
    db.refresh(insp)
    return _serialize_inspection(db, insp)


@router.get("", response_model=list[InspectionOut])
def list_inspections(
    mine: bool = Query(default=False),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> list[InspectionOut]:
    """List field inspection tasks (ADMIN / FIELD_WORKER)."""
    stmt = select(Inspection).order_by(desc(Inspection.assigned_at))
    if mine:
        stmt = stmt.where(Inspection.assigned_to_id == actor.id)
    if status_filter:
        stmt = stmt.where(Inspection.status == status_filter)
    rows = db.scalars(stmt).all()
    return [_serialize_inspection(db, row) for row in rows]


@router.patch("/{inspection_id}", response_model=InspectionOut)
def update_inspection(
    inspection_id: UUID,
    payload: InspectionUpdate,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> InspectionOut:
    """Update inspection progress, notes, and optionally verify linked incident/road."""
    insp = db.get(Inspection, inspection_id)
    if insp is None:
        raise HTTPException(status_code=404, detail="Inspection task not found")

    now = datetime.now(timezone.utc)
    if payload.status is not None:
        insp.status = payload.status.value
        if payload.status == InspectionStatus.IN_PROGRESS and insp.started_at is None:
            insp.started_at = now
        if payload.status == InspectionStatus.COMPLETED:
            if insp.started_at is None:
                insp.started_at = now
            insp.completed_at = now

    if payload.inspection_notes is not None:
        insp.inspection_notes = payload.inspection_notes

    if payload.outcome_verification_status is not None:
        if payload.outcome_verification_status not in {"VERIFIED", "RESOLVED", "STALE", "REJECTED"}:
            raise HTTPException(status_code=422, detail="Invalid outcome_verification_status")
        insp.outcome_verification_status = payload.outcome_verification_status
        incident = db.get(Incident, insp.incident_id)
        if incident is not None:
            incident.verification_status = payload.outcome_verification_status
            incident.verified_at = now
            incident.verified_by_id = actor.id
            if payload.inspection_notes:
                incident.verification_notes = payload.inspection_notes
            linked_reports = db.scalars(select(Report).where(Report.incident_id == incident.id)).all()
            mapped_rep = (
                "VERIFIED"
                if payload.outcome_verification_status in {"VERIFIED", "RESOLVED"}
                else payload.outcome_verification_status
            )
            for rep in linked_reports:
                rep.verification_status = mapped_rep

    if payload.outcome_road_accessibility is not None:
        if payload.outcome_road_accessibility not in {"OPEN", "CAUTION", "RESTRICTED", "CLOSED", "UNKNOWN"}:
            raise HTTPException(status_code=422, detail="Invalid outcome_road_accessibility")
        insp.outcome_road_accessibility = payload.outcome_road_accessibility
        if insp.road_segment_id is not None:
            road = db.get(RoadSegment, insp.road_segment_id)
            if road is not None:
                road.accessibility_status = payload.outcome_road_accessibility

    record_audit_log(
        db,
        action="INSPECTION_UPDATE",
        entity_type="inspection",
        entity_id=str(insp.id),
        actor=actor,
        details={
            "status": insp.status,
            "outcome_verification_status": insp.outcome_verification_status,
            "outcome_road_accessibility": insp.outcome_road_accessibility,
        },
    )
    db.commit()
    db.refresh(insp)
    return _serialize_inspection(db, insp)


@router.post("/{inspection_id}/evidence", response_model=InspectionOut)
async def upload_inspection_evidence(
    inspection_id: UUID,
    file: UploadFile = File(...),
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> InspectionOut:
    """Attach EXIF-stripped field inspection photo evidence to an inspection task."""
    insp = db.get(Inspection, inspection_id)
    if insp is None:
        raise HTTPException(status_code=404, detail="Inspection task not found")

    raw_bytes = await file.read()
    stored = sanitize_and_store_image(raw_bytes, insp.id)
    insp.evidence_storage_key = stored.storage_key
    insp.evidence_content_type = stored.content_type

    record_audit_log(
        db,
        action="INSPECTION_EVIDENCE_UPLOAD",
        entity_type="inspection",
        entity_id=str(insp.id),
        actor=actor,
        details={"storage_key": stored.storage_key, "size_bytes": stored.file_size_bytes},
    )
    db.commit()
    db.refresh(insp)
    return _serialize_inspection(db, insp)


@router.get("/{inspection_id}/evidence")
def serve_inspection_evidence(inspection_id: UUID, db: Session = Depends(get_db)) -> FileResponse:
    """Serve sanitized field inspection evidence photo."""
    insp = db.get(Inspection, inspection_id)
    if insp is None or not insp.evidence_storage_key:
        raise HTTPException(status_code=404, detail="Inspection evidence not found")
    path = resolve_storage_path(insp.evidence_storage_key)
    return FileResponse(path=path, media_type=insp.evidence_content_type or "image/jpeg")
