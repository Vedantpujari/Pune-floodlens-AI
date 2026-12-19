"""Phase 2 integration tests: RBAC auth, photo upload + EXIF stripping, tracking history, and verification."""

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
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
def phase2_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db2") / "test_phase2.db"
    upload_dir = tmp_path_factory.mktemp("uploads2")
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
                email="field@pcmc.test",
                full_name="Field Officer",
                password_hash=hash_password("StrongPass!123"),
                role=UserRole.FIELD_WORKER.value,
                is_active=True,
            )
        )
        db.add(
            User(
                email="admin@pcmc.test",
                full_name="Command Admin",
                password_hash=hash_password("AdminPass!123"),
                role=UserRole.ADMIN.value,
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


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (320, 240), color=(32, 96, 160))
    exif = Image.Exif()
    exif[0x010F] = "TestPhoneVendor"  # Make
    exif[0x0131] = "CameraAppWithGPS"  # Software
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def test_auth_media_exif_and_verification_flow(phase2_env: TestClient):
    client = phase2_env

    # 1. Citizen registration & /auth/me
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "citizen1@wakad.test",
            "full_name": "Aarav Kulkarni",
            "password": "CitizenPassword123",
        },
    )
    assert reg_resp.status_code == 201
    citizen_token = reg_resp.json()["access_token"]
    assert reg_resp.json()["user"]["role"] == "CITIZEN"

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {citizen_token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "citizen1@wakad.test"

    # 2. Submit report as authenticated citizen
    rep_resp = client.post(
        "/api/v1/reports",
        headers={"Authorization": f"Bearer {citizen_token}"},
        json={
            "title": "Knee-deep water near Hinjawadi Road underpass",
            "description": "Drainage overflow blocking left lane.",
            "reported_severity": "SEVERE",
            "latitude": 18.5987,
            "longitude": 73.7604,
            "is_demo": True,
        },
    )
    assert rep_resp.status_code == 201
    report = rep_resp.json()
    report_id = report["id"]
    incident_id = report["incident_id"]
    tracking_code = report["tracking_code"]

    # 3. Reject invalid non-image upload
    bad_upload = client.post(
        f"/api/v1/reports/{report_id}/media",
        headers={"Authorization": f"Bearer {citizen_token}"},
        files={"file": ("evil.txt", b"not an image", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # 4. Upload JPEG with EXIF and verify EXIF is stripped
    jpeg_bytes = _make_jpeg_with_exif()
    upload_resp = client.post(
        f"/api/v1/reports/{report_id}/media",
        headers={"Authorization": f"Bearer {citizen_token}"},
        files={"file": ("wakad_road.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert upload_resp.status_code == 201
    media = upload_resp.json()
    assert media["exif_stripped"] is True
    assert media["width"] == 320
    assert media["height"] == 240

    media_bytes_resp = client.get(media["url"])
    assert media_bytes_resp.status_code == 200
    with Image.open(io.BytesIO(media_bytes_resp.content)) as stored_img:
        assert len(stored_img.getexif()) == 0

    # 5. Citizen report history & tracking lookup
    mine_resp = client.get(
        "/api/v1/reports?mine=true",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert mine_resp.status_code == 200
    assert mine_resp.json()["total"] == 1
    assert len(mine_resp.json()["items"][0]["media_items"]) == 1

    track_resp = client.get(f"/api/v1/reports?tracking_code={tracking_code}")
    assert track_resp.status_code == 200
    assert track_resp.json()["items"][0]["tracking_code"] == tracking_code

    # 6. RBAC: Citizen cannot verify incident (403)
    forbidden_verify = client.post(
        f"/api/v1/incidents/{incident_id}/verify",
        headers={"Authorization": f"Bearer {citizen_token}"},
        json={"verification_status": "VERIFIED"},
    )
    assert forbidden_verify.status_code == 403

    # 7. Field Worker logs in and verifies incident + restricts road
    fw_login = client.post(
        "/api/v1/auth/login",
        json={"email": "field@pcmc.test", "password": "StrongPass!123"},
    )
    assert fw_login.status_code == 200
    fw_token = fw_login.json()["access_token"]

    verify_resp = client.post(
        f"/api/v1/incidents/{incident_id}/verify",
        headers={"Authorization": f"Bearer {fw_token}"},
        json={
            "verification_status": "VERIFIED",
            "severity": "SEVERE",
            "priority_level": "HIGH",
            "road_accessibility_status": "RESTRICTED",
            "verification_notes": "Confirmed standing water on site; traffic diverted.",
        },
    )
    assert verify_resp.status_code == 200
    verified_inc = verify_resp.json()
    assert verified_inc["verification_status"] == "VERIFIED"
    assert verified_inc["verified_by_id"] is not None

    # Overview reflects 1 verified incident and 1 restricted road
    ov = client.get("/api/v1/analytics/overview").json()
    assert ov["verified_incidents"] == 1
    assert ov["restricted_roads"] == 1

    # 8. Admin can view audit logs
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@pcmc.test", "password": "AdminPass!123"},
    )
    admin_token = admin_login.json()["access_token"]
    logs_resp = client.get(
        "/api/v1/audit-logs",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert logs_resp.status_code == 200
    actions = {entry["action"] for entry in logs_resp.json()}
    assert {"USER_REGISTER", "REPORT_SUBMIT", "MEDIA_UPLOAD", "INCIDENT_VERIFY"} <= actions
