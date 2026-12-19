"""Multi-signal duplicate report detection for human review.

Combines:
1. GPS proximity (Haversine meters)
2. Observation timestamp proximity (minutes)
3. Perceptual image hashing (64-bit dHash Hamming similarity)
4. Image color histogram similarity (cosine similarity)
5. Text similarity (TF-IDF cosine similarity across title + description)

Never auto-discards reports; always returns ranked suggestions for human review.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from app.models.report import Report
from app.services.image_features import cosine_similarity_vectors, hamming_similarity


@dataclass
class DuplicateCandidateResult:
    report_id: UUID
    tracking_code: str
    incident_id: Optional[UUID]
    title: str
    reported_severity: str
    verification_status: str
    observed_at: datetime
    duplicate_score: float
    match_strength: str
    gps_distance_meters: float
    time_delta_minutes: float
    phash_similarity: Optional[float]
    image_histogram_similarity: Optional[float]
    text_similarity: float
    reasons: list[str]


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _compute_text_similarities(target_text: str, candidate_texts: list[str]) -> list[float]:
    if not candidate_texts:
        return []
    clean_target = target_text.strip()
    if not clean_target:
        return [0.0] * len(candidate_texts)

    corpus = [clean_target] + [t.strip() for t in candidate_texts]
    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1, stop_words="english")
        matrix = vec.fit_transform(corpus)
        sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        return [round(float(max(0.0, min(1.0, s))), 4) for s in sims]
    except ValueError:
        return [0.0] * len(candidate_texts)


def find_duplicate_candidates(
    db: Session,
    *,
    latitude: float,
    longitude: float,
    title: str,
    description: Optional[str],
    observed_at: datetime,
    target_report_id: Optional[UUID] = None,
    target_phashes: Optional[list[str]] = None,
    target_histograms: Optional[list[list[float]]] = None,
    max_distance_meters: float = 400.0,
    time_window_hours: float = 48.0,
    min_score: float = 0.25,
) -> list[DuplicateCandidateResult]:
    """Identify potential duplicate reports across spatial, temporal, image, and text signals."""
    obs_utc = _ensure_utc(observed_at)
    window_start = obs_utc - timedelta(hours=time_window_hours)
    window_end = obs_utc + timedelta(hours=time_window_hours)

    # Coarse ~0.005 deg (~550m) pre-filter
    deg_pad = max(0.004, max_distance_meters / 111000.0 * 1.4)
    filters = [
        Report.observed_at >= window_start,
        Report.observed_at <= window_end,
        Report.latitude.between(latitude - deg_pad, latitude + deg_pad),
        Report.longitude.between(longitude - deg_pad, longitude + deg_pad),
    ]
    if target_report_id is not None:
        filters.append(Report.id != target_report_id)

    candidates = db.scalars(
        select(Report)
        .options(selectinload(Report.media_items))
        .where(and_(*filters))
    ).all()

    spatial_filtered: list[tuple[Report, float, float]] = []
    for cand in candidates:
        dist_m = _haversine_meters(latitude, longitude, cand.latitude, cand.longitude)
        if dist_m <= max_distance_meters:
            delta_mins = abs((obs_utc - _ensure_utc(cand.observed_at)).total_seconds()) / 60.0
            spatial_filtered.append((cand, dist_m, delta_mins))

    if not spatial_filtered:
        return []

    target_text = f"{title} {description or ''}".strip()
    cand_texts = [f"{c.title} {c.description or ''}".strip() for c, _, _ in spatial_filtered]
    text_sims = _compute_text_similarities(target_text, cand_texts)

    t_phashes = target_phashes or []
    t_hists = target_histograms or []

    results: list[DuplicateCandidateResult] = []
    for (cand, dist_m, delta_mins), text_sim in zip(spatial_filtered, text_sims):
        gps_score = max(0.0, 1.0 - (dist_m / max_distance_meters))
        time_score = max(0.0, 1.0 - (delta_mins / (time_window_hours * 60.0)))

        # Compare image signals if both target and candidate have uploaded media
        cand_phashes = [m.phash for m in cand.media_items if m.phash]
        cand_hists = [m.color_histogram for m in cand.media_items if m.color_histogram]

        best_phash: Optional[float] = None
        if t_phashes and cand_phashes:
            sims = [
                s
                for h1 in t_phashes
                for h2 in cand_phashes
                if (s := hamming_similarity(h1, h2)) is not None
            ]
            if sims:
                best_phash = max(sims)

        best_hist: Optional[float] = None
        if t_hists and cand_hists:
            sims = [
                s
                for v1 in t_hists
                for v2 in cand_hists
                if (s := cosine_similarity_vectors(v1, v2)) is not None
            ]
            if sims:
                best_hist = max(sims)

        # Weighted fusion: adapt cleanly when image evidence is present vs absent
        if best_phash is not None and best_hist is not None:
            composite = (
                0.30 * gps_score
                + 0.18 * time_score
                + 0.22 * best_phash
                + 0.12 * best_hist
                + 0.18 * text_sim
            )
        else:
            composite = 0.48 * gps_score + 0.24 * time_score + 0.28 * text_sim

        composite = round(float(max(0.0, min(1.0, composite))), 4)
        if composite < min_score:
            continue

        reasons: list[str] = []
        if dist_m <= 75.0:
            reasons.append(f"Very close GPS proximity ({dist_m:.1f} m)")
        elif dist_m <= 200.0:
            reasons.append(f"Nearby GPS coordinates ({dist_m:.1f} m)")
        if delta_mins <= 120.0:
            reasons.append(f"Observed within {delta_mins:.0f} min")
        if best_phash is not None and best_phash >= 0.80:
            reasons.append(f"High perceptual image hash match ({best_phash * 100:.0f}%)")
        if best_hist is not None and best_hist >= 0.85:
            reasons.append(f"Similar image color distribution ({best_hist * 100:.0f}%)")
        if text_sim >= 0.35:
            reasons.append(f"Similar report text ({text_sim * 100:.0f}%)")
        if not reasons:
            reasons.append("Within spatial-temporal search corridor")

        strength = "HIGH" if composite >= 0.72 else ("MODERATE" if composite >= 0.48 else "LOW")
        results.append(
            DuplicateCandidateResult(
                report_id=cand.id,
                tracking_code=cand.tracking_code,
                incident_id=cand.incident_id,
                title=cand.title,
                reported_severity=cand.reported_severity,
                verification_status=cand.verification_status,
                observed_at=cand.observed_at,
                duplicate_score=composite,
                match_strength=strength,
                gps_distance_meters=round(dist_m, 2),
                time_delta_minutes=round(delta_mins, 1),
                phash_similarity=best_phash,
                image_histogram_similarity=best_hist,
                text_similarity=text_sim,
                reasons=reasons,
            )
        )

    results.sort(key=lambda r: r.duplicate_score, reverse=True)
    return results
