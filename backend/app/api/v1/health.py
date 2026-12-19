"""Health check and system telemetry endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models.asset import Asset
from app.models.incident import Incident
from app.models.report import Report
from app.models.road_segment import RoadSegment

router = APIRouter(tags=["System"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict:
    """Verify API availability, database connectivity, and spatial dataset counts."""
    settings = get_settings()
    db_dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    db.execute(text("SELECT 1"))

    road_count = db.scalar(select(func.count(RoadSegment.id))) or 0
    asset_count = db.scalar(select(func.count(Asset.id))) or 0
    incident_count = db.scalar(select(func.count(Incident.id))) or 0
    report_count = db.scalar(select(func.count(Report.id))) or 0

    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": {
            "connected": True,
            "dialect": db_dialect,
            "postgis_mode": db_dialect == "postgresql",
        },
        "datasets": {
            "road_segments": road_count,
            "assets": asset_count,
            "incidents": incident_count,
            "reports": report_count,
        },
    }
