"""Pydantic schemas for waterlogging incidents and overview metrics."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class VerificationAction(str, Enum):
    VERIFIED = "VERIFIED"
    RESOLVED = "RESOLVED"
    STALE = "STALE"
    REJECTED = "REJECTED"


class RoadAccessibilityUpdate(str, Enum):
    OPEN = "OPEN"
    CAUTION = "CAUTION"
    RESTRICTED = "RESTRICTED"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"


class IncidentVerifyRequest(BaseModel):
    verification_status: VerificationAction
    severity: Optional[str] = Field(default=None)
    priority_level: Optional[str] = Field(default=None)
    road_accessibility_status: Optional[RoadAccessibilityUpdate] = None
    verification_notes: Optional[str] = Field(default=None, max_length=2000)


class IncidentOut(BaseModel):
    id: UUID
    incident_code: str
    title: str
    description: Optional[str] = None
    severity: str
    verification_status: str
    priority_level: str
    latitude: float
    longitude: float
    locality: str
    road_segment_id: Optional[UUID] = None
    road_name: Optional[str] = None
    report_count: int
    first_observed_at: datetime
    last_observed_at: datetime
    verified_at: Optional[datetime] = None
    verified_by_id: Optional[UUID] = None
    verification_notes: Optional[str] = None
    data_source: str
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class IncidentListResponse(BaseModel):
    items: list[IncidentOut]
    total: int
    limit: int
    offset: int


class OverviewStats(BaseModel):
    total_reports: int
    total_incidents: int
    verified_incidents: int
    pending_verification: int
    high_priority_incidents: int
    restricted_roads: int
    total_road_segments: int
    total_assets: int
    rainfall_status: str
    data_sources: list[dict[str, Optional[str]]]
