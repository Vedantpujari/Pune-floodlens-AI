"""Optional opt-in DEMO DATA scenario seeder for reviewers & interviewers.

Populates clearly-labeled simulated waterlogging records (`is_demo=True`, `[DEMO DATA]`)
alongside real OpenStreetMap Wakad roads & public facilities so reviewers can immediately
explore every module (GIS map, AI image classifier, 5-signal duplicate detector,
risk scoring, asset exposure, hazard-aware routing, field inspections, and Recharts analytics).

Usage:
  python scripts/seed_demo_scenario.py          # Seed DEMO DATA scenario
  python scripts/seed_demo_scenario.py --reset  # Remove DEMO DATA records & reset statuses
"""

from __future__ import annotations

import argparse
import io
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw
from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.security import UserRole, hash_password  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.asset import Asset  # noqa: E402
from app.models.asset_exposure import AssetExposure  # noqa: E402
from app.models.incident import Incident  # noqa: E402
from app.models.inspection import Inspection  # noqa: E402
from app.models.model_prediction import ModelPrediction  # noqa: E402
from app.models.report import Report  # noqa: E402
from app.models.report_media import ReportMedia  # noqa: E402
from app.models.risk_assessment import RiskAssessment  # noqa: E402
from app.models.road_segment import RoadSegment  # noqa: E402
from app.models.user import User  # noqa: E402
from app.schemas.incident import IncidentVerifyRequest, RoadAccessibilityUpdate, VerificationAction  # noqa: E402
from app.schemas.report import ReportCreate, ReportedSeverity  # noqa: E402
from app.services.ai_classifier import classify_waterlogging_image  # noqa: E402
from app.services.exposure_engine import assess_all_asset_exposures  # noqa: E402
from app.services.incident_service import create_report_and_link_incident, verify_incident  # noqa: E402
from app.services.osm_importer import import_wakad_assets, import_wakad_roads  # noqa: E402
from app.services.risk_engine import run_wakad_risk_assessment  # noqa: E402
from app.services.storage import sanitize_and_store_image  # noqa: E402


def _synthetic_street_photo(tint: tuple[int, int, int] = (128, 122, 112)) -> bytes:
    img = Image.new("RGB", (480, 320), color=(90, 98, 108))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 480, 140], fill=(176, 196, 214))
    for x in range(15, 460, 50):
        draw.rectangle([x, 45, x + 32, 140], fill=(115, 110, 105))
    draw.rectangle([0, 140, 480, 320], fill=tint)
    draw.ellipse([55, 180, 420, 295], fill=(175, 182, 188))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _ensure_user(db, email: str, full_name: str, password: str, role: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.flush()
    return user


def reset_demo_records() -> None:
    with SessionLocal() as db:
        demo_incidents = db.scalars(select(Incident).where(Incident.is_demo.is_(True))).all()
        demo_reports = db.scalars(select(Report).where(Report.is_demo.is_(True))).all()

        for rep in demo_reports:
            db.delete(rep)
        for inc in demo_incidents:
            db.delete(inc)

        for road in db.scalars(select(RoadSegment).where(RoadSegment.accessibility_status != "UNKNOWN")).all():
            road.accessibility_status = "UNKNOWN"
        for asset in db.scalars(select(Asset).where(Asset.exposure_status != "INSUFFICIENT_INFO")).all():
            asset.exposure_status = "INSUFFICIENT_INFO"

        db.query(RiskAssessment).delete()
        db.query(AssetExposure).delete()
        db.commit()
    print("Removed all DEMO DATA records and reset road/asset statuses to UNKNOWN / INSUFFICIENT_INFO.")


def seed_demo_scenario() -> None:
    settings = get_settings()
    with SessionLocal() as db:
        if (db.scalar(select(RoadSegment)) is None) and (settings.data_dir / "wakad_roads.geojson").exists():
            import_wakad_roads(db, settings.data_dir / "wakad_roads.geojson")
        if (db.scalar(select(Asset)) is None) and (settings.data_dir / "wakad_assets.geojson").exists():
            import_wakad_assets(db, settings.data_dir / "wakad_assets.geojson")

        existing_demo = db.scalar(select(Report).where(Report.is_demo.is_(True)))
        if existing_demo is not None:
            print("DEMO DATA scenario already present. Run with --reset first to recreate.")
            return

        admin = _ensure_user(db, "admin@floodlens.local", "PCMC Command Admin (Dev)", "FloodLensAdmin!2026", UserRole.ADMIN.value)
        worker = _ensure_user(db, "inspector@floodlens.local", "Wakad Field Inspector (Dev)", "FloodLensField!2026", UserRole.FIELD_WORKER.value)
        citizen = _ensure_user(db, "citizen@floodlens.local", "Wakad Citizen User (Dev)", "FloodLensCitizen!2026", UserRole.CITIZEN.value)
        db.commit()

        now = datetime.now(timezone.utc)
        hospital = db.scalar(select(Asset).where(Asset.category == "hospital"))
        hosp_lat = hospital.latitude if hospital else 18.5965
        hosp_lng = hospital.longitude if hospital else 73.7585
        hosp_name = hospital.name if hospital else "Wakad Hospital Corridor"

        # 1. Verified Severe Demo Incident near a real Wakad Hospital (road CLOSED)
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
                reporter_label="Demo Scenario Seeder",
                is_demo=True,
            ),
            actor=citizen,
        )
        img1 = _synthetic_street_photo((125, 118, 108))
        st1 = sanitize_and_store_image(img1, r1.id)
        m1 = ReportMedia(
            report_id=r1.id,
            uploaded_by_id=citizen.id,
            storage_key=st1.storage_key,
            original_filename="demo_hospital_approach.jpg",
            content_type=st1.content_type,
            file_size_bytes=st1.file_size_bytes,
            sha256_hash=st1.sha256_hash,
            width=st1.width,
            height=st1.height,
            exif_stripped=True,
            phash=st1.phash,
            color_histogram=st1.color_histogram,
        )
        db.add(m1)
        db.flush()

        cls1 = classify_waterlogging_image(img1)
        db.add(
            ModelPrediction(
                report_id=r1.id,
                media_id=m1.id,
                model_name=cls1.model_name,
                model_version=cls1.model_version,
                predicted_category=cls1.predicted_category,
                confidence_score=cls1.confidence_score,
                class_probabilities=cls1.class_probabilities,
                preprocessing_summary=cls1.preprocessing_summary,
                human_verified_label=cls1.predicted_category,
                human_verified_by_id=worker.id,
                human_verified_at=now - timedelta(minutes=25),
                human_review_notes="Simulated demo review confirmation.",
            )
        )
        db.commit()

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

        # 2 & 3. Two nearby reports with matching image & similar text (triggers 5-signal Duplicate Detector)
        dup_img = _synthetic_street_photo((142, 134, 122))
        r2 = create_report_and_link_incident(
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
        st2 = sanitize_and_store_image(dup_img, r2.id)
        db.add(
            ReportMedia(
                report_id=r2.id,
                uploaded_by_id=citizen.id,
                storage_key=st2.storage_key,
                original_filename="demo_wakad_chowk_1.jpg",
                content_type=st2.content_type,
                file_size_bytes=st2.file_size_bytes,
                sha256_hash=st2.sha256_hash,
                width=st2.width,
                height=st2.height,
                exif_stripped=True,
                phash=st2.phash,
                color_histogram=st2.color_histogram,
            )
        )

        r3 = create_report_and_link_incident(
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
        st3 = sanitize_and_store_image(dup_img, r3.id)
        db.add(
            ReportMedia(
                report_id=r3.id,
                uploaded_by_id=citizen.id,
                storage_key=st3.storage_key,
                original_filename="demo_wakad_chowk_2.jpg",
                content_type=st3.content_type,
                file_size_bytes=st3.file_size_bytes,
                sha256_hash=st3.sha256_hash,
                width=st3.width,
                height=st3.height,
                exif_stripped=True,
                phash=st3.phash,
                color_histogram=st3.color_histogram,
            )
        )

        # 4. Minor unverified observation + assigned field inspection task
        r4 = create_report_and_link_incident(
            db,
            ReportCreate(
                title="[DEMO DATA] Minor gutter overflow on Hinjawadi Link Corridor",
                description="Simulated observation awaiting field inspection.",
                reported_severity=ReportedSeverity.MINOR,
                latitude=18.6022,
                longitude=73.7535,
                observed_at=now - timedelta(minutes=15),
                is_demo=True,
            ),
            actor=citizen,
        )
        db.add(
            Inspection(
                inspection_code="INSP-WKD-DEMO01",
                incident_id=r4.incident_id,
                road_segment_id=r4.road_segment_id,
                assigned_to_id=worker.id,
                assigned_by_id=admin.id,
                status="ASSIGNED",
                priority="MEDIUM",
                inspection_notes="[DEMO DATA] Verify drain grate clearance and road passability.",
            )
        )
        db.commit()

        # Run risk & asset exposure engine
        run_wakad_risk_assessment(db)
        assess_all_asset_exposures(db)

        print("Seeded DEMO DATA scenario successfully (4 demo reports, 3 demo incidents, 1 inspection, risk & asset assessments).")
        print("Dev logins:")
        print("  ADMIN:        admin@floodlens.local / FloodLensAdmin!2026")
        print("  FIELD_WORKER: inspector@floodlens.local / FloodLensField!2026")
        print("  CITIZEN:      citizen@floodlens.local / FloodLensCitizen!2026")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or reset optional DEMO DATA scenario.")
    parser.add_argument("--reset", action="store_true", help="Remove DEMO DATA records")
    args = parser.parse_args()
    if args.reset:
        reset_demo_records()
    else:
        seed_demo_scenario()


if __name__ == "__main__":
    main()
