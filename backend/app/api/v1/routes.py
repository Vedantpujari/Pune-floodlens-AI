"""Route impact analysis API endpoint."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.risk import RouteAnalyzeRequest, RouteAnalyzeResponse
from app.services.routing_engine import analyze_wakad_routes

router = APIRouter(prefix="/routes", tags=["Route Analysis"])


@router.post("/analyze", response_model=RouteAnalyzeResponse)
def analyze_routes(
    payload: RouteAnalyzeRequest,
    db: Session = Depends(get_db),
) -> RouteAnalyzeResponse:
    """Compute hazard-aware route options across Wakad avoiding confirmed closures."""
    try:
        result = analyze_wakad_routes(
            db,
            origin_lat=payload.origin_lat,
            origin_lng=payload.origin_lng,
            dest_lat=payload.dest_lat,
            dest_lng=payload.dest_lng,
            avoid_reported_hazards=payload.avoid_reported_hazards,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RouteAnalyzeResponse(**result)
