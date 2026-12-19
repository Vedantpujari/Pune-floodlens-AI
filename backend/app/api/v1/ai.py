"""AI image classification, duplicate report detection, and model evaluation endpoints."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.security import UserRole, get_optional_current_user, require_roles
from app.db.session import get_db
from app.models.model_prediction import ModelPrediction
from app.models.report import Report
from app.models.report_media import ReportMedia
from app.models.user import User
from app.schemas.ai import (
    ClassificationResponse,
    DuplicateCandidateOut,
    DuplicateDetectRequest,
    DuplicateDetectResponse,
    ModelInfoResponse,
    PredictionOut,
    PredictionReviewRequest,
)
from app.services.ai_classifier import (
    CATEGORY_LABELS,
    DEPTH_DISCLAIMER,
    WATERLOGGING_CATEGORIES,
    classify_waterlogging_image,
    load_saved_evaluation_metrics,
)
from app.services.audit_service import record_audit_log
from app.services.duplicate_detector import find_duplicate_candidates
from app.services.storage import resolve_storage_path

router = APIRouter(prefix="/ai", tags=["AI Intelligence"])


@router.post("/classify-image", response_model=ClassificationResponse)
async def classify_image(
    request: Request,
    media_id: Optional[UUID] = Query(default=None),
    file: Optional[UploadFile] = File(default=None),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> ClassificationResponse:
    """Classify waterlogging appearance in an uploaded street photo or stored ReportMedia."""
    # Support JSON body {"media_id": "..."} as well as multipart/query
    if media_id is None and file is None:
        content_type = request.headers.get("content-type", "")
        if "application/json" in content_type:
            try:
                body = await request.json()
                raw_mid = body.get("media_id")
                if raw_mid:
                    media_id = UUID(str(raw_mid))
            except Exception as exc:
                raise HTTPException(status_code=422, detail="Invalid JSON payload") from exc

    if media_id is None and file is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either a multipart 'file' upload or a 'media_id'.",
        )

    linked_media: Optional[ReportMedia] = None
    if media_id is not None:
        linked_media = db.get(ReportMedia, media_id)
        if linked_media is None:
            raise HTTPException(status_code=404, detail="Report media not found")
        img_bytes = resolve_storage_path(linked_media.storage_key).read_bytes()
    else:
        assert file is not None
        img_bytes = await file.read()
        if not img_bytes:
            raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    try:
        result = classify_waterlogging_image(img_bytes)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to decode or classify image: {exc}",
        ) from exc

    prediction_id: Optional[UUID] = None
    report_id: Optional[UUID] = linked_media.report_id if linked_media else None
    if linked_media is not None:
        pred = ModelPrediction(
            report_id=linked_media.report_id,
            media_id=linked_media.id,
            model_name=result.model_name,
            model_version=result.model_version,
            predicted_category=result.predicted_category,
            confidence_score=result.confidence_score,
            class_probabilities=result.class_probabilities,
            preprocessing_summary=result.preprocessing_summary,
            disclaimer=result.disclaimer,
        )
        db.add(pred)
        db.flush()
        record_audit_log(
            db,
            action="AI_IMAGE_CLASSIFY",
            entity_type="model_prediction",
            entity_id=str(pred.id),
            actor=current_user,
            details={
                "media_id": str(linked_media.id),
                "predicted_category": pred.predicted_category,
                "confidence_score": pred.confidence_score,
                "model_version": pred.model_version,
            },
        )
        db.commit()
        prediction_id = pred.id

    return ClassificationResponse(
        prediction_id=prediction_id,
        report_id=report_id,
        media_id=linked_media.id if linked_media else None,
        model_name=result.model_name,
        model_version=result.model_version,
        is_finetuned=result.is_finetuned,
        predicted_category=result.predicted_category,
        predicted_label=result.predicted_label,
        confidence_score=result.confidence_score,
        class_probabilities=result.class_probabilities,
        preprocessing_summary=result.preprocessing_summary,
        disclaimer=result.disclaimer,
    )


@router.post("/detect-duplicates", response_model=DuplicateDetectResponse)
def detect_duplicates(
    payload: DuplicateDetectRequest,
    db: Session = Depends(get_db),
) -> DuplicateDetectResponse:
    """Detect potential duplicate waterlogging reports across GPS, time, image, and text signals."""
    target_phashes: list[str] = []
    target_hists: list[list[float]] = []

    if payload.report_id is not None:
        report = db.scalar(
            select(Report)
            .options(selectinload(Report.media_items))
            .where(Report.id == payload.report_id)
        )
        if report is None:
            raise HTTPException(status_code=404, detail="Target report not found")

        latitude = report.latitude
        longitude = report.longitude
        title = report.title
        description = report.description
        observed_at = report.observed_at
        target_phashes = [m.phash for m in report.media_items if m.phash]
        target_hists = [m.color_histogram for m in report.media_items if m.color_histogram]
    else:
        if payload.latitude is None or payload.longitude is None or not payload.title:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Provide either 'report_id' or ('latitude', 'longitude', and 'title').",
            )
        latitude = payload.latitude
        longitude = payload.longitude
        title = payload.title
        description = payload.description
        observed_at = payload.observed_at or datetime.now(timezone.utc)

    suggestions = find_duplicate_candidates(
        db,
        latitude=latitude,
        longitude=longitude,
        title=title,
        description=description,
        observed_at=observed_at,
        target_report_id=payload.report_id,
        target_phashes=target_phashes,
        target_histograms=target_hists,
        max_distance_meters=payload.max_distance_meters,
        time_window_hours=payload.time_window_hours,
        min_score=payload.min_score,
    )

    return DuplicateDetectResponse(
        target_report_id=payload.report_id,
        candidates_evaluated_window_meters=payload.max_distance_meters,
        candidates_evaluated_window_hours=payload.time_window_hours,
        requires_human_review=True,
        policy_note=(
            "Duplicate suggestions require human review. Reports are never automatically "
            "discarded to prevent suppressing valid citizen observations."
        ),
        suggestions=[
            DuplicateCandidateOut(
                report_id=s.report_id,
                tracking_code=s.tracking_code,
                incident_id=s.incident_id,
                title=s.title,
                reported_severity=s.reported_severity,
                verification_status=s.verification_status,
                observed_at=s.observed_at,
                duplicate_score=s.duplicate_score,
                match_strength=s.match_strength,
                gps_distance_meters=s.gps_distance_meters,
                time_delta_minutes=s.time_delta_minutes,
                phash_similarity=s.phash_similarity,
                image_histogram_similarity=s.image_histogram_similarity,
                text_similarity=s.text_similarity,
                reasons=s.reasons,
            )
            for s in suggestions
        ],
    )


@router.get("/model-info", response_model=ModelInfoResponse)
def get_model_info(db: Session = Depends(get_db)) -> ModelInfoResponse:
    """Return active AI model version, categories, live human-review telemetry, and eval metrics."""
    settings = get_settings()
    onnx_path = Path(settings.ai_model_onnx_path) if settings.ai_model_onnx_path else None
    is_finetuned = bool(onnx_path and onnx_path.exists())

    total_predictions = db.scalar(select(func.count(ModelPrediction.id))) or 0
    reviewed_rows = db.scalars(
        select(ModelPrediction).where(ModelPrediction.human_verified_label.is_not(None))
    ).all()
    reviewed_count = len(reviewed_rows)
    agreement_rate = (
        round(
            sum(
                1 for r in reviewed_rows if r.human_verified_label == r.predicted_category
            )
            / reviewed_count,
            4,
        )
        if reviewed_count > 0
        else None
    )

    offline_eval = load_saved_evaluation_metrics()

    return ModelInfoResponse(
        model_name=(
            "MobileNetV3-ONNX (Fine-tuned)"
            if is_finetuned
            else "FloodLens Baseline CV Feature Analyzer"
        ),
        model_version=onnx_path.stem if is_finetuned and onnx_path else "floodlens-cv-baseline-v1.0.0",
        is_finetuned_on_labelled_dataset=is_finetuned,
        supported_categories=[
            {"code": cat, "label": CATEGORY_LABELS[cat]} for cat in WATERLOGGING_CATEGORIES
        ],
        depth_disclaimer=DEPTH_DISCLAIMER,
        live_telemetry={
            "total_predictions_stored": total_predictions,
            "human_reviewed_predictions": reviewed_count,
            "human_model_agreement_rate": agreement_rate,
        },
        offline_evaluation=offline_eval,
        evaluation_status=(
            "OFFLINE_EVALUATION_AVAILABLE"
            if offline_eval
            else "NOT_YET_EVALUATED_ON_LABELLED_DATASET"
        ),
    )


@router.get("/predictions", response_model=list[PredictionOut])
def list_predictions(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[PredictionOut]:
    """List stored AI image classification predictions ordered newest first."""
    rows = db.scalars(
        select(ModelPrediction).order_by(desc(ModelPrediction.created_at)).limit(limit)
    ).all()
    return [PredictionOut.model_validate(r) for r in rows]


@router.post("/predictions/{prediction_id}/review", response_model=PredictionOut)
def review_prediction(
    prediction_id: UUID,
    payload: PredictionReviewRequest,
    actor: User = Depends(require_roles(UserRole.ADMIN, UserRole.FIELD_WORKER)),
    db: Session = Depends(get_db),
) -> PredictionOut:
    """Human verification or override of an AI image classification (ADMIN / FIELD_WORKER)."""
    if payload.human_verified_label not in WATERLOGGING_CATEGORIES:
        raise HTTPException(
            status_code=422,
            detail=f"human_verified_label must be one of: {', '.join(WATERLOGGING_CATEGORIES)}",
        )

    pred = db.get(ModelPrediction, prediction_id)
    if pred is None:
        raise HTTPException(status_code=404, detail="Prediction not found")

    pred.human_verified_label = payload.human_verified_label
    pred.human_verified_by_id = actor.id
    pred.human_verified_at = datetime.now(timezone.utc)
    pred.human_review_notes = payload.notes

    record_audit_log(
        db,
        action="AI_PREDICTION_REVIEW",
        entity_type="model_prediction",
        entity_id=str(pred.id),
        actor=actor,
        details={
            "predicted_category": pred.predicted_category,
            "human_verified_label": pred.human_verified_label,
        },
    )
    db.commit()
    db.refresh(pred)
    return PredictionOut.model_validate(pred)
