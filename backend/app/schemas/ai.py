"""Pydantic schemas for AI image classification, duplicate detection, and model governance."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ClassificationResponse(BaseModel):
    prediction_id: Optional[UUID] = None
    report_id: Optional[UUID] = None
    media_id: Optional[UUID] = None
    model_name: str
    model_version: str
    is_finetuned: bool
    predicted_category: str
    predicted_label: str
    confidence_score: float
    class_probabilities: dict[str, float]
    preprocessing_summary: dict[str, Any]
    human_verified_label: Optional[str] = None
    disclaimer: str


class PredictionOut(BaseModel):
    id: UUID
    report_id: Optional[UUID] = None
    media_id: Optional[UUID] = None
    model_name: str
    model_version: str
    predicted_category: str
    confidence_score: float
    class_probabilities: dict[str, float]
    preprocessing_summary: dict[str, Any]
    human_verified_label: Optional[str] = None
    human_verified_by_id: Optional[UUID] = None
    human_verified_at: Optional[datetime] = None
    human_review_notes: Optional[str] = None
    disclaimer: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PredictionReviewRequest(BaseModel):
    human_verified_label: str
    notes: Optional[str] = Field(default=None, max_length=1000)


class DuplicateDetectRequest(BaseModel):
    report_id: Optional[UUID] = None
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    observed_at: Optional[datetime] = None
    max_distance_meters: float = Field(default=400.0, ge=25.0, le=5000.0)
    time_window_hours: float = Field(default=48.0, ge=1.0, le=720.0)
    min_score: float = Field(default=0.25, ge=0.0, le=1.0)


class DuplicateCandidateOut(BaseModel):
    report_id: UUID
    tracking_code: str
    incident_id: Optional[UUID] = None
    title: str
    reported_severity: str
    verification_status: str
    observed_at: datetime
    duplicate_score: float
    match_strength: str
    gps_distance_meters: float
    time_delta_minutes: float
    phash_similarity: Optional[float] = None
    image_histogram_similarity: Optional[float] = None
    text_similarity: float
    reasons: list[str]


class DuplicateDetectResponse(BaseModel):
    target_report_id: Optional[UUID] = None
    candidates_evaluated_window_meters: float
    candidates_evaluated_window_hours: float
    requires_human_review: bool = True
    policy_note: str
    suggestions: list[DuplicateCandidateOut]


class ModelInfoResponse(BaseModel):
    model_name: str
    model_version: str
    is_finetuned_on_labelled_dataset: bool
    supported_categories: list[dict[str, str]]
    depth_disclaimer: str
    live_telemetry: dict[str, Any]
    offline_evaluation: Optional[dict[str, Any]] = None
    evaluation_status: str
