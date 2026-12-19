"""Citizen waterlogging report submission, history, and media upload endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import get_current_user, get_optional_current_user
from app.db.session import get_db
from app.models.report import Report
from app.models.report_media import ReportMedia
from app.models.user import User
from app.schemas.report import ReportCreate, ReportListResponse, ReportMediaOut, ReportOut
from app.services.audit_service import record_audit_log
from app.services.incident_service import create_report_and_link_incident
from app.services.storage import resolve_storage_path, sanitize_and_store_image

router = APIRouter(tags=["Reports & Media"])


def _serialize_media(media: ReportMedia) -> ReportMediaOut:
    return ReportMediaOut(
        id=media.id,
        report_id=media.report_id,
        original_filename=media.original_filename,
        content_type=media.content_type,
        file_size_bytes=media.file_size_bytes,
        sha256_hash=media.sha256_hash,
        width=media.width,
        height=media.height,
        exif_stripped=media.exif_stripped,
        url=f"/api/v1/media/{media.id}",
        created_at=media.created_at,
    )


def _serialize_report(report: Report) -> ReportOut:
    return ReportOut(
        id=report.id,
        tracking_code=report.tracking_code,
        title=report.title,
        description=report.description,
        reported_severity=report.reported_severity,
        latitude=report.latitude,
        longitude=report.longitude,
        locality=report.locality,
        road_segment_id=report.road_segment_id,
        incident_id=report.incident_id,
        user_id=report.user_id,
        observed_at=report.observed_at,
        verification_status=report.verification_status,
        reporter_label=report.reporter_label,
        data_source=report.data_source,
        is_demo=report.is_demo,
        created_at=report.created_at,
        media_items=[_serialize_media(m) for m in (report.media_items or [])],
    )


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def submit_report(
    payload: ReportCreate,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> ReportOut:
    """Submit a new waterlogging observation and link it to a tracked incident."""
    report = create_report_and_link_incident(db, payload, actor=current_user)
    return _serialize_report(report)


@router.get("/reports", response_model=ReportListResponse)
def list_reports(
    mine: bool = Query(default=False, description="Filter to the current authenticated user's reports"),
    tracking_code: Optional[str] = Query(default=None, description="Lookup by tracking code"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> ReportListResponse:
    """List submitted waterlogging reports with optional tracking-code or personal history filter."""
    filters = []
    if mine:
        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to view personal report history.",
            )
        filters.append(Report.user_id == current_user.id)
    if tracking_code:
        filters.append(Report.tracking_code == tracking_code.strip().upper())

    where_clause = and_(*filters) if filters else True
    total = db.scalar(select(func.count(Report.id)).where(where_clause)) or 0
    rows = db.scalars(
        select(Report)
        .options(selectinload(Report.media_items))
        .where(where_clause)
        .order_by(desc(Report.observed_at), desc(Report.created_at))
        .offset(offset)
        .limit(limit)
    ).all()
    return ReportListResponse(
        items=[_serialize_report(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/reports/{report_id}", response_model=ReportOut)
def get_report(report_id: UUID, db: Session = Depends(get_db)) -> ReportOut:
    """Retrieve a single report by UUID including uploaded media metadata."""
    report = db.scalar(
        select(Report).options(selectinload(Report.media_items)).where(Report.id == report_id)
    )
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return _serialize_report(report)


@router.post(
    "/reports/{report_id}/media",
    response_model=ReportMediaOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_report_media(
    report_id: UUID,
    file: UploadFile = File(...),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> ReportMediaOut:
    """Validate, strip EXIF privacy metadata, and store a report photograph."""
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")

    if report.user_id is not None and current_user is not None:
        if current_user.role == "CITIZEN" and report.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot attach media to another citizen's report.",
            )

    raw_bytes = await file.read()
    stored = sanitize_and_store_image(raw_bytes, report_id)

    media = ReportMedia(
        report_id=report.id,
        uploaded_by_id=current_user.id if current_user else None,
        storage_key=stored.storage_key,
        original_filename=(file.filename or "upload.jpg")[:255],
        content_type=stored.content_type,
        file_size_bytes=stored.file_size_bytes,
        sha256_hash=stored.sha256_hash,
        width=stored.width,
        height=stored.height,
        exif_stripped=stored.exif_stripped,
        phash=stored.phash,
        color_histogram=stored.color_histogram,
    )
    db.add(media)
    db.flush()

    record_audit_log(
        db,
        action="MEDIA_UPLOAD",
        entity_type="report_media",
        entity_id=str(media.id),
        actor=current_user,
        details={
            "report_id": str(report.id),
            "content_type": media.content_type,
            "file_size_bytes": media.file_size_bytes,
            "exif_stripped": media.exif_stripped,
        },
    )
    db.commit()
    db.refresh(media)
    return _serialize_media(media)


@router.get("/media/{media_id}")
def serve_media(media_id: UUID, db: Session = Depends(get_db)) -> FileResponse:
    """Serve sanitized uploaded media from object storage."""
    media = db.get(ReportMedia, media_id)
    if media is None:
        raise HTTPException(status_code=404, detail="Media item not found")
    path = resolve_storage_path(media.storage_key)
    return FileResponse(
        path=path,
        media_type=media.content_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )
