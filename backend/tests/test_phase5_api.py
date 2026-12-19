"""Phase 5 integration tests: field inspection assignment/completion and DB-backed analytics."""

import io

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
from app.services.osm_importer import import_wakad_assets, import_wakad_roads


@pytest.fixture(scope="module")
def phase5_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db5") / "test_phase5.db"
    upload_dir = tmp_path_factory.mktemp("uploads5")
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
        import_wakad_assets(db, settings.data_dir / "wakad_assets.geojson")
        fw = User(
            email="fw5@pcmc.test",
            full_name="Inspector Deshmukh",
            password_hash=hash_password("WorkerPass!123"),
            role=UserRole.FIELD_WORKER.value,
            is_active=True,
        )
        adm = User(
            email="adm5@pcmc.test",
            full_name="PCMC Admin",
            password_hash=hash_password("AdminPass!123"),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        cit = User(
            email="cit5@wakad.test",
            full_name="Citizen Tester",
            password_hash=hash_password("CitizenPass!123"),
            role=UserRole.CITIZEN.value,
            is_active=True,
        )
        db.add_all([fw, adm, cit])
        db.commit()
        fw_id = str(fw.id)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, fw_id
    app.dependency_overrides.clear()
    settings.upload_storage_dir = orig_upload_dir
    engine.dispose()


def _sample_photo_bytes() -> bytes:
    img = Image.new("RGB", (180, 140), color=(70, 90, 120))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_field_inspections_and_analytics_flow(phase5_env):
    client, fw_id = phase5_env

    rep = client.post(
        "/api/v1/reports",
        json={
            "title": "Blocked storm grate on Parkhe Wasti Road",
            "reported_severity": "SIGNIFICANT",
            "latitude": 18.5987,
            "longitude": 73.7604,
            "is_demo": True,
        },
    ).json()
    inc_id = rep["incident_id"]

    cit_token = client.post(
        "/api/v1/auth/login",
        json={"email": "cit5@wakad.test", "password": "CitizenPass!123"},
    ).json()["access_token"]

    adm_token = client.post(
        "/api/v1/auth/login",
        json={"email": "adm5@pcmc.test", "password": "AdminPass!123"},
    ).json()["access_token"]

    fw_token = client.post(
        "/api/v1/auth/login",
        json={"email": "fw5@pcmc.test", "password": "WorkerPass!123"},
    ).json()["access_token"]

    # 1. Citizen cannot assign or view inspections
    assert (
        client.post(
            "/api/v1/inspections",
            headers={"Authorization": f"Bearer {cit_token}"},
            json={"incident_id": inc_id},
        ).status_code
        == 403
    )

    # 2. Admin assigns inspection to field worker
    assign_resp = client.post(
        "/api/v1/inspections",
        headers={"Authorization": f"Bearer {adm_token}"},
        json={
            "incident_id": inc_id,
            "assigned_to_id": fw_id,
            "priority": "HIGH",
            "inspection_notes": "Inspect storm drain & lane status.",
        },
    )
    assert assign_resp.status_code == 201
    insp = assign_resp.json()
    assert insp["inspection_code"].startswith("INSP-WKD-")
    assert insp["status"] == "ASSIGNED"

    # 3. Field worker sees task in mine=true, starts it, uploads evidence, completes it
    mine_list = client.get(
        "/api/v1/inspections?mine=true",
        headers={"Authorization": f"Bearer {fw_token}"},
    ).json()
    assert len(mine_list) == 1

    client.patch(
        f"/api/v1/inspections/{insp['id']}",
        headers={"Authorization": f"Bearer {fw_token}"},
        json={"status": "IN_PROGRESS"},
    )

    ev_resp = client.post(
        f"/api/v1/inspections/{insp['id']}/evidence",
        headers={"Authorization": f"Bearer {fw_token}"},
        files={"file": ("field.jpg", _sample_photo_bytes(), "image/jpeg")},
    )
    assert ev_resp.status_code == 200
    assert ev_resp.json()["evidence_url"] is not None

    done_resp = client.patch(
        f"/api/v1/inspections/{insp['id']}",
        headers={"Authorization": f"Bearer {fw_token}"},
        json={
            "status": "COMPLETED",
            "inspection_notes": "Confirmed waterlogging; drain cleared partially.",
            "outcome_verification_status": "VERIFIED",
            "outcome_road_accessibility": "CAUTION",
        },
    )
    assert done_resp.status_code == 200
    assert done_resp.json()["status"] == "COMPLETED"
    assert done_resp.json()["completed_at"] is not None

    # 4. Analytics reflect live DB counts & turnaround
    weekly = client.get("/api/v1/analytics/weekly").json()
    assert len(weekly["series"]) == 1
    assert weekly["series"][0]["verified"] == 1
    assert weekly["inspections_summary"]["completed"] == 1
    assert weekly["verification_turnaround"]["verified_count"] == 1

    hotspots = client.get("/api/v1/analytics/hotspots").json()
    assert len(hotspots["hotspots"]) == 1
    assert hotspots["hotspots"][0]["verified_count"] == 1
    assert any(x["status"] == "CAUTION" and x["count"] == 1 for x in hotspots["road_accessibility_distribution"])
    assert "DATA UNAVAILABLE" in hotspots["subward_boundary_status"]
