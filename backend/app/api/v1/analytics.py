"""Database-backed municipal overview, weekly trends, and hotspot analytics API endpoints."""

from collections import defaultdict
from datetime import timezone
from statistics import median

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.asset import Asset
from app.models.incident import Incident
from app.models.inspection import Inspection
from app.models.report import Report
from app.models.road_segment import RoadSegment
from app.schemas.incident import OverviewStats

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _ensure_utc(dt):
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


@router.get("/overview", response_model=OverviewStats)
def get_overview_stats(db: Session = Depends(get_db)) -> OverviewStats:
    """Return real database-backed command overview counters and data source status."""
    from sqlalchemy import case

    total_reports = db.scalar(select(func.count(Report.id))) or 0

    inc_agg = db.execute(
        select(
            func.count(Incident.id),
            func.sum(case((Incident.verification_status == "VERIFIED", 1), else_=0)),
            func.sum(case((Incident.verification_status == "UNVERIFIED", 1), else_=0)),
            func.sum(case((Incident.priority_level.in_(["HIGH", "CRITICAL"]), 1), else_=0)),
        )
    ).one()
    total_incidents = inc_agg[0] or 0
    verified_incidents = int(inc_agg[1] or 0)
    pending_verification = int(inc_agg[2] or 0)
    high_priority_incidents = int(inc_agg[3] or 0)

    road_agg = db.execute(
        select(
            func.count(RoadSegment.id),
            func.sum(case((RoadSegment.accessibility_status.in_(["RESTRICTED", "CLOSED"]), 1), else_=0)),
            func.max(RoadSegment.source_updated_at),
        )
    ).one()
    total_road_segments = road_agg[0] or 0
    restricted_roads = int(road_agg[1] or 0)
    road_updated = road_agg[2]

    asset_agg = db.execute(
        select(func.count(Asset.id), func.max(Asset.source_updated_at))
    ).one()
    total_assets = asset_agg[0] or 0
    asset_updated = asset_agg[1]

    return OverviewStats(
        total_reports=total_reports,
        total_incidents=total_incidents,
        verified_incidents=verified_incidents,
        pending_verification=pending_verification,
        high_priority_incidents=high_priority_incidents,
        restricted_roads=restricted_roads,
        total_road_segments=total_road_segments,
        total_assets=total_assets,
        rainfall_status="DATA UNAVAILABLE — IMD live station feed not yet connected",
        data_sources=[
            {
                "name": "OpenStreetMap Road Network (Wakad)",
                "status": "CONNECTED" if total_road_segments > 0 else "DATA UNAVAILABLE",
                "last_updated": road_updated.isoformat() if road_updated else None,
            },
            {
                "name": "OpenStreetMap Public Facilities (Wakad)",
                "status": "CONNECTED" if total_assets > 0 else "DATA UNAVAILABLE",
                "last_updated": asset_updated.isoformat() if asset_updated else None,
            },
            {
                "name": "India Meteorological Department (IMD)",
                "status": "DATA UNAVAILABLE",
                "last_updated": None,
            },
        ],
    )


@router.get("/weekly")
def get_weekly_analytics(db: Session = Depends(get_db)) -> dict:
    """Return database-backed weekly incident/report volume and verification turnaround metrics."""
    incidents = db.scalars(select(Incident)).all()
    reports = db.scalars(select(Report)).all()
    inspections = db.scalars(select(Inspection)).all()

    weekly_buckets: dict[str, dict[str, int]] = defaultdict(
        lambda: {"incidents": 0, "verified": 0, "reports": 0}
    )
    verification_minutes: list[float] = []

    for inc in incidents:
        obs = _ensure_utc(inc.first_observed_at)
        iso_year, iso_week, _ = obs.isocalendar()
        key = f"{iso_year}-W{iso_week:02d}"
        weekly_buckets[key]["incidents"] += 1
        if inc.verification_status == "VERIFIED":
            weekly_buckets[key]["verified"] += 1
        if inc.verified_at is not None:
            ver_dt = _ensure_utc(inc.verified_at)
            mins = max(0.0, (ver_dt - obs).total_seconds() / 60.0)
            verification_minutes.append(mins)

    for rep in reports:
        obs = _ensure_utc(rep.observed_at)
        iso_year, iso_week, _ = obs.isocalendar()
        key = f"{iso_year}-W{iso_week:02d}"
        weekly_buckets[key]["reports"] += 1

    series = [
        {"week": week, **counts}
        for week, counts in sorted(weekly_buckets.items())
    ]

    return {
        "series": series,
        "verification_turnaround": {
            "verified_count": len(verification_minutes),
            "avg_minutes": (
                round(sum(verification_minutes) / len(verification_minutes), 1)
                if verification_minutes
                else None
            ),
            "median_minutes": (
                round(median(verification_minutes), 1)
                if verification_minutes
                else None
            ),
        },
        "inspections_summary": {
            "total": len(inspections),
            "completed": sum(1 for i in inspections if i.status == "COMPLETED"),
            "in_progress": sum(1 for i in inspections if i.status == "IN_PROGRESS"),
            "assigned": sum(1 for i in inspections if i.status == "ASSIGNED"),
        },
    }


@router.get("/hotspots")
def get_hotspot_analytics(db: Session = Depends(get_db)) -> dict:
    """Return repeated waterlogging road hotspots, road accessibility mix, and asset exposure mix."""
    incidents = db.scalars(select(Incident)).all()
    roads = db.scalars(select(RoadSegment)).all()
    assets = db.scalars(select(Asset)).all()

    road_by_id = {r.id: r for r in roads}

    hotspot_map: dict[str, dict] = {}
    for inc in incidents:
        road = road_by_id.get(inc.road_segment_id) if inc.road_segment_id else None
        key = str(road.id) if road else f"unsnapped:{inc.locality}"
        label = (road.name or f"Unnamed {road.highway_type}") if road else f"{inc.locality} (Unsnapped)"
        if key not in hotspot_map:
            hotspot_map[key] = {
                "location": label,
                "road_segment_id": str(road.id) if road else None,
                "incident_count": 0,
                "report_count": 0,
                "severe_count": 0,
                "verified_count": 0,
            }
        hotspot_map[key]["incident_count"] += 1
        hotspot_map[key]["report_count"] += inc.report_count
        if inc.severity == "SEVERE":
            hotspot_map[key]["severe_count"] += 1
        if inc.verification_status == "VERIFIED":
            hotspot_map[key]["verified_count"] += 1

    hotspots = sorted(
        hotspot_map.values(),
        key=lambda h: (h["incident_count"], h["report_count"]),
        reverse=True,
    )[:15]

    road_acc_counts: dict[str, int] = defaultdict(int)
    for r in roads:
        road_acc_counts[r.accessibility_status] += 1

    asset_exp_counts: dict[str, int] = defaultdict(int)
    for a in assets:
        asset_exp_counts[a.exposure_status] += 1

    return {
        "hotspots": hotspots,
        "road_accessibility_distribution": [
            {"status": k, "count": v} for k, v in sorted(road_acc_counts.items())
        ],
        "asset_exposure_distribution": [
            {"status": k, "count": v} for k, v in sorted(asset_exp_counts.items())
        ],
        "subward_boundary_status": (
            "DATA UNAVAILABLE — Wakad official PCMC sub-ward boundary polygons not yet imported."
        ),
    }
