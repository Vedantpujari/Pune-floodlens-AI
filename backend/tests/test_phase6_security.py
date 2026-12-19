"""Phase 6 security, RBAC boundary, and input validation integration tests."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.security import UserRole, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User


@pytest.fixture(scope="module")
def phase6_env(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db6") / "test_phase6.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSessionLocal() as db:
        db.add_all(
            [
                User(
                    email="adm6@pcmc.test",
                    full_name="Security Admin",
                    password_hash=hash_password("AdminPass!123"),
                    role=UserRole.ADMIN.value,
                    is_active=True,
                ),
                User(
                    email="cit6@wakad.test",
                    full_name="Regular Citizen",
                    password_hash=hash_password("CitizenPass!123"),
                    role=UserRole.CITIZEN.value,
                    is_active=True,
                ),
                User(
                    email="disabled6@wakad.test",
                    full_name="Disabled User",
                    password_hash=hash_password("DisabledPass!123"),
                    role=UserRole.CITIZEN.value,
                    is_active=False,
                ),
            ]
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
    engine.dispose()


def test_security_headers_rbac_and_validation(phase6_env: TestClient):
    client = phase6_env

    # 1. Security headers present on responses
    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == 200
    assert health_resp.headers.get("x-content-type-options") == "nosniff"
    assert health_resp.headers.get("x-frame-options") == "DENY"
    assert health_resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # 2. Tampered / malformed JWT rejected with 401
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code
        == 401
    )

    # 3. Disabled account cannot log in
    disabled_login = client.post(
        "/api/v1/auth/login",
        json={"email": "disabled6@wakad.test", "password": "DisabledPass!123"},
    )
    assert disabled_login.status_code == 403

    # 4. Citizen blocked from admin endpoints (403)
    cit_token = client.post(
        "/api/v1/auth/login",
        json={"email": "cit6@wakad.test", "password": "CitizenPass!123"},
    ).json()["access_token"]

    assert (
        client.get("/api/v1/auth/users", headers={"Authorization": f"Bearer {cit_token}"}).status_code
        == 403
    )
    assert (
        client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {cit_token}"}).status_code
        == 403
    )

    # 5. Admin promotes citizen to FIELD_WORKER and audit log captures it
    adm_token = client.post(
        "/api/v1/auth/login",
        json={"email": "adm6@pcmc.test", "password": "AdminPass!123"},
    ).json()["access_token"]

    users = client.get(
        "/api/v1/auth/users", headers={"Authorization": f"Bearer {adm_token}"}
    ).json()
    cit_user = next(u for u in users if u["email"] == "cit6@wakad.test")

    promote_resp = client.patch(
        f"/api/v1/auth/users/{cit_user['id']}/role",
        headers={"Authorization": f"Bearer {adm_token}"},
        json={"role": "FIELD_WORKER", "is_active": True},
    )
    assert promote_resp.status_code == 200
    assert promote_resp.json()["role"] == "FIELD_WORKER"

    logs = client.get(
        "/api/v1/audit-logs", headers={"Authorization": f"Bearer {adm_token}"}
    ).json()
    assert any(l["action"] == "USER_ROLE_UPDATE" for l in logs)

    # 6. Oversized upload rejected with 413
    rep = client.post(
        "/api/v1/reports",
        json={
            "title": "Size limit check",
            "latitude": 18.5987,
            "longitude": 73.7604,
            "is_demo": True,
        },
    ).json()
    settings = get_settings()
    oversized_bytes = b"0" * ((settings.max_upload_mb * 1024 * 1024) + 1024)
    upload_413 = client.post(
        f"/api/v1/reports/{rep['id']}/media",
        files={"file": ("huge.jpg", oversized_bytes, "image/jpeg")},
    )
    assert upload_413.status_code == 413

    # 7. Invalid geospatial bbox rejected cleanly with 422
    assert client.get("/api/v1/geo/roads?bbox=73.8,18.6,73.7,18.5").status_code == 422
    assert client.get("/api/v1/geo/roads?bbox=bad,bbox").status_code == 422
