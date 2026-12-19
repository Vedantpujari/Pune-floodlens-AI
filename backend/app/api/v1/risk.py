"""Street-level risk assessment, heatmap, and priority-list API endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.security import get_optional_current_user
from app.db.session import get_db
from app.models.risk_assessment import RiskAssessment
from app.models.road_segment import RoadSegment
from app.models.user import User
from app.schemas.risk import RiskAssessRequest, RiskAssessmentOut
from app.services.audit_service import record_audit_log
from app.services.exposure_engine import assess_all_asset_exposures
from app.services.risk_engine import run_wakad_risk_assessment

router = APIRouter(prefix="/risk", tags=["Risk Engine"])


def _latest_assessments_by_road(db: Session) -> list[tuple[RiskAssessment, RoadSegment]]:
    rows = db.execute(
        select(RiskAssessment, RoadSegment)
        .join(RoadSegment, RiskAssessment.road_segment_id == RoadSegment.id)
        .order_by(desc(RiskAssessment.created_at))
    ).all()
    seen_roads = set()
    latest: list[tuple[RiskAssessment, RoadSegment]] = []
    for ra, seg in rows:
        if seg.id not in seen_roads:
            seen_roads.add(seg.id)
            latest.append((ra, seg))
    return latest


@router.post("/assess")
def assess_risk(
    payload: RiskAssessRequest = RiskAssessRequest(),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Run transparent rule-based street-level risk and asset exposure assessment."""
    assessments = run_wakad_risk_assessment(db, road_segment_id=payload.road_segment_id)
    exposures = assess_all_asset_exposures(db) if payload.include_asset_exposure else []

    record_audit_log(
        db,
        action="RISK_ASSESS_RUN",
        entity_type="risk_assessment",
        entity_id=str(payload.road_segment_id or "wakad_corridors"),
        actor=current_user,
        details={
            "segments_assessed": len(assessments),
            "assets_assessed": len(exposures),
        },
    )
    db.commit()

    return {
        "segments_assessed": len(assessments),
        "assets_assessed": len(exposures),
        "model_version": "floodlens-rule-risk-v1.0",
        "note": "Missing environmental layers (rainfall/elevation) are marked UNKNOWN, never SAFE.",
    }


@router.get("/priority-list", response_model=list[RiskAssessmentOut])
def get_priority_list(
    priority_category: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[RiskAssessmentOut]:
    """Return latest street-level risk assessments ordered by priority and risk score."""
    latest = _latest_assessments_by_road(db)
    if priority_category:
        latest = [(ra, seg) for ra, seg in latest if ra.priority_category == priority_category]

    latest.sort(
        key=lambda pair: (
            pair[0].risk_score is not None,
            pair[0].risk_score if pair[0].risk_score is not None else -1.0,
        ),
        reverse=True,
    )

    return [
        RiskAssessmentOut(
            id=ra.id,
            road_segment_id=ra.road_segment_id,
            road_name=seg.name,
            highway_type=seg.highway_type,
            accessibility_status=seg.accessibility_status,
            incident_id=ra.incident_id,
            risk_score=ra.risk_score,
            priority_category=ra.priority_category,
            evidence_quality=ra.evidence_quality,
            contributing_factors=ra.contributing_factors,
            model_version=ra.model_version,
            last_observation_at=ra.last_observation_at,
            disclaimer=ra.disclaimer,
            created_at=ra.created_at,
        )
        for ra, seg in latest[:limit]
    ]


@router.get("/heatmap")
def get_risk_heatmap(db: Session = Depends(get_db)) -> dict:
    """Return assessed road segment geometries as GeoJSON FeatureCollection for risk visualization."""
    latest = _latest_assessments_by_road(db)
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": seg.geojson_coords},
            "properties": {
                "assessment_id": str(ra.id),
                "road_segment_id": str(seg.id),
                "road_name": seg.name,
                "highway_type": seg.highway_type,
                "accessibility_status": seg.accessibility_status,
                "risk_score": ra.risk_score,
                "priority_category": ra.priority_category,
                "evidence_quality": ra.evidence_quality,
                "last_observation_at": (
                    ra.last_observation_at.isoformat() if ra.last_observation_at else None
                ),
            },
        }
        for ra, seg in latest
    ]
    return {
        "type": "FeatureCollection",
        "metadata": {
            "model_version": "floodlens-rule-risk-v1.0",
            "total_assessed_segments": len(features),
            "disclaimer": "Rule-based prioritization only; missing information is marked UNKNOWN.",
        },
        "features": features,
    }
