"""Phase 3 integration tests: AI image classification, model governance, and 5-signal duplicate detection."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.security import UserRole, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User
from app.services.osm_importer import import_wakad_roads


@pytest.fixture(scope="module")
def phase3_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db3") / "test_phase3.db"
    upload_dir = tmp_path_factory.mktemp("uploads3")
    settings = get_settings()
    orig_upload_dir = settings.upload_storage_dir
    settings.upload_storage_dir = str(upload_dir)

    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSessionLocal() as db:
        import_wakad_roads(db, settings.data_dir / "wakad_roads.geojson")
        db.add(
            User(
                email="worker3@pcmc.test",
                full_name="AI Reviewer",
                password_hash=hash_password("WorkerPass!123"),
                role=UserRole.FIELD_WORKER.value,
                is_active=True,
            )
        )
        db.commit()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    settings.upload_storage_dir = orig_upload_dir
    engine.dispose()


def _make_street_image_bytes() -> bytes:
    img = Image.new("RGB", (320, 240), color=(95, 100, 108))
    draw = ImageDraw.Draw(img)
    # Upper skyline / buildings with texture
    draw.rectangle([0, 0, 320, 110], fill=(175, 195, 215))
    for x in range(10, 310, 35):
        draw.rectangle([x, 30, x + 22, 110], fill=(120, 115, 110))
    # Lower reflective muddy water surface
    draw.rectangle([0, 120, 320, 240], fill=(135, 125, 112))
    draw.ellipse([40, 145, 280, 225], fill=(182, 184, 186))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_black_unusable_bytes() -> bytes:
    img = Image.new("RGB", (200, 200), color=(3, 3, 3))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_ai_classify_unusable_and_media_review(phase3_env: TestClient):
    client = phase3_env

    # 1. Direct upload of dark unusable image -> UNCERTAIN_OR_UNUSABLE
    unusable_resp = client.post(
        "/api/v1/ai/classify-image",
        files={"file": ("dark.jpg", _make_black_unusable_bytes(), "image/jpeg")},
    )
    assert unusable_resp.status_code == 200
    u_data = unusable_resp.json()
    assert u_data["predicted_category"] == "UNCERTAIN_OR_UNUSABLE"
    assert u_data["preprocessing_summary"]["usable"] is False
    assert "water depth" in u_data["disclaimer"].lower()

    # 2. Submit Report A + upload street image + classify by media_id
    street_bytes = _make_street_image_bytes()
    rep_a = client.post(
        "/api/v1/reports",
        json={
            "title": "Waterlogging near Bhumkar Chowk underpass",
            "description": "Standing muddy water covering left lane near Wakad bridge.",
            "reported_severity": "SIGNIFICANT",
            "latitude": 18.5990,
            "longitude": 73.7610,
            "is_demo": True,
        },
    ).json()

    media_a = client.post(
        f"/api/v1/reports/{rep_a['id']}/media",
        files={"file": ("street_a.jpg", street_bytes, "image/jpeg")},
    ).json()

    cls_resp = client.post(f"/api/v1/ai/classify-image?media_id={media_a['id']}")
    assert cls_resp.status_code == 200
    cls_data = cls_resp.json()
    assert cls_data["prediction_id"] is not None
    assert len(cls_data["class_probabilities"]) == 5
    assert abs(sum(cls_data["class_probabilities"].values()) - 1.0) < 0.02

    # 3. Human verification of AI prediction (FIELD_WORKER)
    fw_token = client.post(
        "/api/v1/auth/login",
        json={"email": "worker3@pcmc.test", "password": "WorkerPass!123"},
    ).json()["access_token"]

    review_resp = client.post(
        f"/api/v1/ai/predictions/{cls_data['prediction_id']}/review",
        headers={"Authorization": f"Bearer {fw_token}"},
        json={
            "human_verified_label": cls_data["predicted_category"],
            "notes": "Confirmed visual surface waterlogging.",
        },
    )
    assert review_resp.status_code == 200
    assert review_resp.json()["human_verified_label"] == cls_data["predicted_category"]

    # 4. Model info reports live telemetry accurately
    info = client.get("/api/v1/ai/model-info").json()
    assert info["live_telemetry"]["total_predictions_stored"] == 1
    assert info["live_telemetry"]["human_reviewed_predictions"] == 1
    assert info["live_telemetry"]["human_model_agreement_rate"] == 1.0

    # 5. Duplicate detection: submit Report B ~22m away with same photo & similar text
    rep_b = client.post(
        "/api/v1/reports",
        json={
            "title": "Waterlogging at Bhumkar Chowk underpass",
            "description": "Standing muddy water blocking left lane near Wakad bridge.",
            "reported_severity": "SIGNIFICANT",
            "latitude": 18.59915,
            "longitude": 73.76115,
            "is_demo": True,
        },
    ).json()

    client.post(
        f"/api/v1/reports/{rep_b['id']}/media",
        files={"file": ("street_b.jpg", street_bytes, "image/jpeg")},
    )

    dup_resp = client.post(
        "/api/v1/ai/detect-duplicates",
        json={"report_id": rep_b["id"]},
    )
    assert dup_resp.status_code == 200
    dup_data = dup_resp.json()
    assert dup_data["requires_human_review"] is True
    assert len(dup_data["suggestions"]) >= 1
    top = dup_data["suggestions"][0]
    assert top["report_id"] == rep_a["id"]
    assert top["match_strength"] == "HIGH"
    assert top["gps_distance_meters"] < 50.0
    assert top["phash_similarity"] == 1.0
    assert top["image_histogram_similarity"] == 1.0
    assert top["text_similarity"] > 0.3
