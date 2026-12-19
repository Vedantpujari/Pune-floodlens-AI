"""Pydantic schemas for citizen waterlogging reports and media attachments."""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ReportedSeverity(str, Enum):
    NO_WATERLOGGING = "NO_WATERLOGGING"
    MINOR = "MINOR"
    SIGNIFICANT = "SIGNIFICANT"
    SEVERE = "SEVERE"
    UNKNOWN = "UNKNOWN"


class ReportMediaOut(BaseModel):
    id: UUID
    report_id: UUID
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_hash: str
    width: Optional[int] = None
    height: Optional[int] = None
    exif_stripped: bool
    url: str
    created_at: datetime


class ReportCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    reported_severity: ReportedSeverity = ReportedSeverity.SIGNIFICANT
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    locality: str = Field(default="Wakad, Pimpri-Chinchwad", max_length=120)
    observed_at: Optional[datetime] = None
    reporter_label: Optional[str] = Field(default=None, max_length=120)
    is_demo: bool = False


class ReportOut(BaseModel):
    id: UUID
    tracking_code: str
    title: str
    description: Optional[str] = None
    reported_severity: str
    latitude: float
    longitude: float
    locality: str
    road_segment_id: Optional[UUID] = None
    incident_id: Optional[UUID] = None
    user_id: Optional[UUID] = None
    observed_at: datetime
    verification_status: str
    reporter_label: Optional[str] = None
    data_source: str
    is_demo: bool
    created_at: datetime
    media_items: list[ReportMediaOut] = []


class ReportListResponse(BaseModel):
    items: list[ReportOut]
    total: int
    limit: int
    offset: int
