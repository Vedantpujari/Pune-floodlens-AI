"""Phase 1 integration tests for database connectivity, OSM road/asset APIs, and reporting."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services.osm_importer import import_wakad_assets, import_wakad_roads


@pytest.fixture(scope="module")
def test_client(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "test_floodlens.db"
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
    engine.dispose()


def test_health_endpoint(test_client: TestClient):
    resp = test_client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"]["connected"] is True
    assert data["datasets"]["road_segments"] > 2000
    assert data["datasets"]["assets"] > 50


def test_wakad_roads_geojson(test_client: TestClient):
    resp = test_client.get("/api/v1/geo/roads?limit=100")
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "FeatureCollection"
    assert data["metadata"]["total_count"] > 2000
    assert len(data["features"]) == 100
    first = data["features"][0]
    assert first["geometry"]["type"] == "LineString"
    assert len(first["geometry"]["coordinates"]) >= 2
    lng, lat = first["geometry"]["coordinates"][0]
    assert 73.73 <= lng <= 73.79
    assert 18.57 <= lat <= 18.62


def test_wakad_assets_geojson(test_client: TestClient):
    resp = test_client.get("/api/v1/geo/assets")
    assert resp.status_code == 200
    data = resp.json()
    assert data["type"] == "FeatureCollection"
    assert len(data["features"]) > 50
    first = data["features"][0]
    assert first["geometry"]["type"] == "Point"
    assert first["properties"]["category"] in {
        "hospital",
        "clinic",
        "school",
        "fire_station",
        "police",
        "civic_facility",
    }


def test_submit_report_and_create_incident(test_client: TestClient):
    # Coordinates near Wakad Chowk / Datta Mandir Road
    payload = {
        "title": "Waterlogging near Wakad Chowk",
        "description": "Standing rainwater near curb slowing two-wheelers.",
        "reported_severity": "SIGNIFICANT",
        "latitude": 18.5987,
        "longitude": 73.7604,
        "locality": "Wakad, Pimpri-Chinchwad",
        "reporter_label": "Phase1 Integration Test",
        "is_demo": True,
    }
    post_resp = test_client.post("/api/v1/reports", json=payload)
    assert post_resp.status_code == 201
    created = post_resp.json()
    assert created["tracking_code"].startswith("FL-WKD-")
    assert created["incident_id"] is not None
    assert created["verification_status"] == "UNVERIFIED"
    assert created["is_demo"] is True

    # Verify incident appears in incidents list and snaps to a Wakad road segment
    inc_resp = test_client.get(f"/api/v1/incidents/{created['incident_id']}")
    assert inc_resp.status_code == 200
    inc = inc_resp.json()
    assert inc["report_count"] == 1
    assert inc["road_segment_id"] is not None
    assert inc["verification_status"] == "UNVERIFIED"

    # Verify overview counts match DB
    ov_resp = test_client.get("/api/v1/analytics/overview")
    assert ov_resp.status_code == 200
    ov = ov_resp.json()
    assert ov["total_reports"] == 1
    assert ov["total_incidents"] == 1
    assert ov["pending_verification"] == 1
    assert ov["verified_incidents"] == 0
    assert "DATA UNAVAILABLE" in ov["rainfall_status"]
