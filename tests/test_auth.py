import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from weather_backend.api.application import app
from weather_backend.auth.password_hashing import hash_password
from weather_backend.storage.database import get_session
from weather_backend.storage.models import Base, User, WeatherSnapshot


@pytest.fixture
def api_client():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def setup_db() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            captured_at = datetime.now(tz=UTC)
            session.add(
                User(
                    username="alice",
                    password_hash=hash_password("correct-password"),
                )
            )
            session.add(
                WeatherSnapshot(
                    temperature=99,
                    humidity=99,
                    source_timestamp=captured_at + timedelta(days=1),
                    source_timestamp_epoch=1_900_000_000,
                    captured_at=captured_at - timedelta(seconds=1),
                    raw={"temperature": {}, "humidity": {}},
                )
            )
            session.add(
                WeatherSnapshot(
                    temperature=21.5,
                    humidity=48,
                    source_timestamp=captured_at,
                    source_timestamp_epoch=int(captured_at.timestamp()),
                    captured_at=captured_at,
                    raw={"temperature": {}, "humidity": {}},
                )
            )
            await session.commit()

    async def override_get_session():
        async with session_factory() as session:
            yield session

    asyncio.run(setup_db())
    app.dependency_overrides[get_session] = override_get_session

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    asyncio.run(engine.dispose())


def test_password_login_allows_access_and_logout_revokes_token(api_client: TestClient) -> None:
    login_response = api_client.post(
        "/auth/password",
        json={"username": "alice", "password": "correct-password"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    metrics_response = api_client.get(
        "/api/v1/weather/primary/latest",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert metrics_response.status_code == 200
    assert metrics_response.json()["temp"] == 21.5
    assert metrics_response.json()["hum"] == 48
    assert "sensor_ok" not in metrics_response.json()
    assert "external_sensor_ok" not in metrics_response.json()
    assert metrics_response.json()["metric_timestamp"] is not None

    legacy_response = api_client.get(
        "/api/v1/weather/latest",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert legacy_response.status_code == 200
    assert legacy_response.json() == {
        "id": metrics_response.json()["id"],
        "temp": 21.5,
        "hum": 48,
        "external_hum": None,
        "external_temp": None,
        "metric_timestamp": metrics_response.json()["metric_timestamp"],
        "external_metric_timestamp": None,
        "captured_at": metrics_response.json()["captured_at"],
        "external_captured_at": None,
    }

    logout_response = api_client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout_response.status_code == 204

    revoked_response = api_client.get(
        "/api/v1/weather/primary/latest",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert revoked_response.status_code == 401
    assert revoked_response.json()["detail"] == "Bearer token has been revoked"


def test_password_login_rejects_invalid_credentials(api_client: TestClient) -> None:
    response = api_client.post(
        "/auth/password",
        json={"username": "alice", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


def test_google_login_uses_verified_identity(api_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_verify_google_id_token(token: str) -> dict:
        assert token == "google-id-token"
        return {"sub": "google-subject", "email": "alice@example.com"}

    monkeypatch.setattr(
        "weather_backend.api.routers.auth.verify_google_id_token",
        fake_verify_google_id_token,
    )

    response = api_client.post("/auth/google", json={"id_token": "google-id-token"})

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["access_token"]


def test_legacy_weather_endpoint_is_deprecated(api_client: TestClient) -> None:
    operation = api_client.get("/openapi.json").json()["paths"][
        "/api/v1/weather/latest"
    ]["get"]

    assert operation["deprecated"] is True
