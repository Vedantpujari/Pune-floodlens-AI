"""Opt-in lightweight DEMO DATA bootstrap for public read-only/serverless showcases.

Activated only when ENABLE_DEMO_SEED=true. Creates clearly labeled [DEMO DATA]
incidents, reports, risk scores, and asset exposures using real Wakad OSM records.
No predictable or reusable passwords are created.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import UserRole, hash_password
from app.models.asset import Asset
from app.models.user import User
from app.schemas.incident import (
    IncidentVerifyRequest,
    RoadAccessibilityUpdate,
    VerificationAction,
)
from app.schemas.report import ReportCreate, ReportedSeverity
from app.services.exposure_engine import assess_all_asset_exposures
from app.services.incident_service import (
    create_report_and_link_incident,
    verify_incident,
)
from app.services.risk_engine import run_wakad_risk_assessment


def _get_or_create_demo_actor(db: Session, email: str, full_name: str, role: str) -> User:
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        return existing
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        role=role,
        is_active=False,
    )
    db.add(user)
    db.flush()
    return user


def seed_lightweight_demo_records(db: Session) -> None:
    """Populate clearly-labeled [DEMO DATA] records for immediate reviewer exploration."""
    worker = _get_or_create_demo_actor(
        db,
        "demo-system-inspector@floodlens.internal",
        "Demo Inspector (System)",
        UserRole.FIELD_WORKER.value,
    )
    citizen = _get_or_create_demo_actor(
        db,
        "demo-system-citizen@floodlens.internal",
        "Demo Citizen (System)",
        UserRole.CITIZEN.value,
    )
    db.commit()

    now = datetime.now(timezone.utc)
    hospital = db.scalar(select(Asset).where(Asset.category == "hospital"))
    hosp_lat = hospital.latitude if hospital else 18.5965
    hosp_lng = hospital.longitude if hospital else 73.7585
    hosp_name = hospital.name if hospital else "Wakad Hospital Corridor"

    r1 = create_report_and_link_incident(
        db,
        ReportCreate(
            title=f"[DEMO DATA] Severe waterlogging near {hosp_name}",
            description="Simulated review scenario: standing water blocking curb lane near hospital approach.",
            reported_severity=ReportedSeverity.SEVERE,
            latitude=hosp_lat,
            longitude=hosp_lng,
            locality="Wakad, Pimpri-Chinchwad",
            observed_at=now - timedelta(minutes=55),
            reporter_label="Demo Showcase",
            is_demo=True,
        ),
        actor=citizen,
    )
    verify_incident(
        db,
        r1.incident_id,
        IncidentVerifyRequest(
            verification_status=VerificationAction.VERIFIED,
            severity="SEVERE",
            priority_level="CRITICAL",
            road_accessibility_status=RoadAccessibilityUpdate.CLOSED,
            verification_notes="[DEMO DATA] Simulated verified closure for route-avoidance demo.",
        ),
        actor=worker,
    )

    create_report_and_link_incident(
        db,
        ReportCreate(
            title="[DEMO DATA] Waterlogging at Wakad Chowk Junction",
            description="Simulated observation: stormwater accumulation slowing two-wheelers.",
            reported_severity=ReportedSeverity.SIGNIFICANT,
            latitude=18.5987,
            longitude=73.7604,
            observed_at=now - timedelta(minutes=40),
            is_demo=True,
        ),
        actor=citizen,
    )

    create_report_and_link_incident(
        db,
        ReportCreate(
            title="[DEMO DATA] Standing water near Wakad Chowk signal",
            description="Simulated duplicate report: stormwater accumulation slowing traffic.",
            reported_severity=ReportedSeverity.SIGNIFICANT,
            latitude=18.59885,
            longitude=73.76055,
            observed_at=now - timedelta(minutes=22),
            is_demo=True,
        ),
        actor=citizen,
    )

    create_report_and_link_incident(
        db,
        ReportCreate(
            title="[DEMO DATA] Minor curb pooling near Hinjawadi-Wakad Flyover",
            description="Simulated observation: slow drainage near bus stop approach.",
            reported_severity=ReportedSeverity.MINOR,
            latitude=18.5919,
            longitude=73.7524,
            observed_at=now - timedelta(minutes=15),
            is_demo=True,
        ),
        actor=citizen,
    )

    run_wakad_risk_assessment(db)
    assess_all_asset_exposures(db)
    db.commit()
