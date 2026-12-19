"""Pydantic schemas for street-level risk assessments, asset exposure, and route analysis."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class RiskAssessRequest(BaseModel):
    road_segment_id: Optional[UUID] = None
    include_asset_exposure: bool = True


class RiskAssessmentOut(BaseModel):
    id: UUID
    road_segment_id: UUID
    road_name: Optional[str] = None
    highway_type: Optional[str] = None
    accessibility_status: Optional[str] = None
    incident_id: Optional[UUID] = None
    risk_score: Optional[float] = None
    priority_category: str
    evidence_quality: str
    contributing_factors: dict[str, Any]
    model_version: str
    last_observation_at: Optional[datetime] = None
    disclaimer: str
    created_at: datetime


class AssetExposureOut(BaseModel):
    id: UUID
    asset_id: UUID
    asset_name: str
    asset_category: str
    latitude: float
    longitude: float
    exposure_category: str
    distance_to_incident_meters: Optional[float] = None
    affected_access_roads_count: int
    explanation: dict[str, Any]
    assessed_at: datetime


class NearbyAssetOut(BaseModel):
    id: UUID
    name: str
    category: str
    address: Optional[str] = None
    latitude: float
    longitude: float
    distance_meters: float
    exposure_status: str


class RouteAnalyzeRequest(BaseModel):
    origin_lat: float = Field(..., ge=-90.0, le=90.0)
    origin_lng: float = Field(..., ge=-180.0, le=180.0)
    dest_lat: float = Field(..., ge=-90.0, le=90.0)
    dest_lng: float = Field(..., ge=-180.0, le=180.0)
    avoid_reported_hazards: bool = True


class RouteOptionOut(BaseModel):
    strategy: str
    label: str
    passable: bool
    distance_meters: float
    estimated_minutes: float
    warnings: list[str]
    road_names: list[str]
    geometry: dict[str, Any]


class RouteAnalyzeResponse(BaseModel):
    origin: dict[str, float]
    destination: dict[str, float]
    closed_segments_excluded: int
    safety_disclaimer: str
    routes: list[RouteOptionOut]
