"""Pydantic schemas for field inspection task assignment, updates, and evidence."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class InspectionStatus(str, Enum):
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class InspectionCreate(BaseModel):
    incident_id: UUID
    assigned_to_id: Optional[UUID] = None
    priority: str = Field(default="MEDIUM", max_length=32)
    inspection_notes: Optional[str] = Field(default=None, max_length=2000)


class InspectionUpdate(BaseModel):
    status: Optional[InspectionStatus] = None
    inspection_notes: Optional[str] = Field(default=None, max_length=2000)
    outcome_verification_status: Optional[str] = Field(default=None, max_length=32)
    outcome_road_accessibility: Optional[str] = Field(default=None, max_length=32)


class InspectionOut(BaseModel):
    id: UUID
    inspection_code: str
    incident_id: UUID
    incident_code: Optional[str] = None
    incident_title: Optional[str] = None
    incident_latitude: Optional[float] = None
    incident_longitude: Optional[float] = None
    road_segment_id: Optional[UUID] = None
    road_name: Optional[str] = None
    assigned_to_id: Optional[UUID] = None
    assigned_to_name: Optional[str] = None
    assigned_by_id: Optional[UUID] = None
    status: str
    priority: str
    inspection_notes: Optional[str] = None
    outcome_verification_status: Optional[str] = None
    outcome_road_accessibility: Optional[str] = None
    evidence_url: Optional[str] = None
    assigned_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
