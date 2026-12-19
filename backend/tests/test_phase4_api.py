"""Phase 4 integration tests: street-level risk engine, asset exposure, and route impact analysis."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.security import UserRole, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.asset import Asset
from app.models.road_segment import RoadSegment
from app.models.user import User
from app.services.osm_importer import import_wakad_assets, import_wakad_roads


@pytest.fixture(scope="module")
def phase4_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db4") / "test_phase4.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    settings = get_settings()
    with TestingSessionLocal() as db:
        import_wakad_roads(db, settings.data_dir / "wakad_roads.geojson")
        import_wakad_assets(db, settings.data_dir / "wakad_assets.geojson")
        db.add(
            User(
                email="worker4@pcmc.test",
                full_name="Risk Analyst",
                password_hash=hash_password("WorkerPass!123"),
                role=UserRole.FIELD_WORKER.value,
                is_active=True,
            )
        )
        db.commit()
        sample_hospital = db.scalar(select(Asset).where(Asset.category == "hospital"))
        unobserved_road = db.scalar(
            select(RoadSegment).where(RoadSegment.highway_type == "residential")
        )
        hospital_coords = (sample_hospital.latitude, sample_hospital.longitude, sample_hospital.name)
        unobserved_road_id = str(unobserved_road.id)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, hospital_coords, unobserved_road_id
    app.dependency_overrides.clear()
    engine.dispose()


def test_risk_engine_unknown_vs_verified_exposure_and_routing(phase4_env):
    client, (hosp_lat, hosp_lng, hosp_name), unobserved_road_id = phase4_env

    # 1. Assessing an unobserved UNKNOWN road segment returns UNKNOWN, not SAFE
    unknown_assess = client.post(
        "/api/v1/risk/assess",
        json={"road_segment_id": unobserved_road_id, "include_asset_exposure": False},
    )
    assert unknown_assess.status_code == 200
    plist = client.get("/api/v1/risk/priority-list").json()
    unknown_entry = next(x for x in plist if x["road_segment_id"] == unobserved_road_id)
    assert unknown_entry["priority_category"] == "UNKNOWN"
    assert unknown_entry["risk_score"] is None
    assert unknown_entry["evidence_quality"] == "INSUFFICIENT_EVIDENCE"
    assert unknown_entry["contributing_factors"]["rainfall_context"]["status"] == "UNKNOWN"

    # 2. Submit a severe report right next to a real Wakad hospital and verify it as CLOSED
    rep = client.post(
        "/api/v1/reports",
        json={
            "title": f"Severe flooding outside {hosp_name}",
            "reported_severity": "SEVERE",
            "latitude": hosp_lat,
            "longitude": hosp_lng,
            "is_demo": True,
        },
    ).json()

    fw_token = client.post(
        "/api/v1/auth/login",
        json={"email": "worker4@pcmc.test", "password": "WorkerPass!123"},
    ).json()["access_token"]

    verify_resp = client.post(
        f"/api/v1/incidents/{rep['incident_id']}/verify",
        headers={"Authorization": f"Bearer {fw_token}"},
        json={
            "verification_status": "VERIFIED",
            "severity": "SEVERE",
            "priority_level": "CRITICAL",
            "road_accessibility_status": "CLOSED",
            "verification_notes": "Approach road blocked by deep standing water.",
        },
    )
    assert verify_resp.status_code == 200

    # 3. Re-run full Wakad risk + asset exposure assessment
    assess_all = client.post("/api/v1/risk/assess", json={"include_asset_exposure": True})
    assert assess_all.status_code == 200
    assert assess_all.json()["assets_assessed"] > 50

    priority_items = client.get("/api/v1/risk/priority-list").json()
    top = priority_items[0]
    assert top["risk_score"] is not None
    assert top["risk_score"] >= 70.0
    assert top["priority_category"] in {"HIGH", "CRITICAL"}
    assert top["contributing_factors"]["elevation_context"]["status"] == "UNKNOWN"

    heatmap = client.get("/api/v1/risk/heatmap").json()
    assert heatmap["type"] == "FeatureCollection"
    assert len(heatmap["features"]) >= 1

    # 4. Asset exposure distinguishes PHYSICALLY_AFFECTED vs INSUFFICIENT_INFO
    nearby = client.get(f"/api/v1/geo/nearby-assets?lat={hosp_lat}&lng={hosp_lng}&radius_meters=300").json()
    assert any(a["name"] == hosp_name for a in nearby)

    exposures = client.get("/api/v1/geo/asset-exposures").json()
    hosp_exp = next(e for e in exposures if e["asset_name"] == hosp_name)
    assert hosp_exp["exposure_category"] == "PHYSICALLY_AFFECTED"
    assert any(e["exposure_category"] == "INSUFFICIENT_INFO" for e in exposures)

    # 5. Route Impact Analysis across real Wakad OSM graph avoids CLOSED segment
    route_resp = client.post(
        "/api/v1/routes/analyze",
        json={
            "origin_lat": 18.5910,
            "origin_lng": 73.7510,
            "dest_lat": 18.6060,
            "dest_lng": 73.7710,
            "avoid_reported_hazards": True,
        },
    )
    assert route_resp.status_code == 200
    route_data = route_resp.json()
    assert "Never rely solely" in route_data["safety_disclaimer"]
    assert route_data["closed_segments_excluded"] >= 1
    assert len(route_data["routes"]) >= 1
    primary = route_data["routes"][0]
    assert primary["strategy"] == "HAZARD_AWARE_PRIMARY"
    assert primary["passable"] is True
    assert primary["distance_meters"] > 500.0
    assert len(primary["geometry"]["coordinates"]) >= 2
