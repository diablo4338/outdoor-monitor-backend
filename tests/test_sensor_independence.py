import asyncio
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from weather_backend.api.errors import ControlledApiError
from weather_backend.api.routers.weather import (
    latest_external_weather,
    latest_primary_weather,
    latest_weather,
)
from weather_backend.api.services.weather import ensure_sensor_available
from weather_backend.storage.models import Base, ExternalWeatherSnapshot, WeatherSnapshot


def test_sensor_error_distinguishes_prometheus_failure_from_missing_metrics() -> None:
    now = datetime.now(tz=UTC)
    unavailable_snapshot = WeatherSnapshot(
        temperature=18,
        humidity=45,
        source_timestamp=now,
        source_timestamp_epoch=int(now.timestamp()),
        captured_at=now,
        raw=None,
    )
    with pytest.raises(ControlledApiError) as unavailable_error:
        ensure_sensor_available(unavailable_snapshot)
    assert unavailable_error.value.code == "metrics_server_unavailable"
    assert unavailable_error.value.message == "Сервер с метриками не отвечает."
    assert unavailable_error.value.clear_data is True

    missing_metrics_snapshot = WeatherSnapshot(
        temperature=None,
        humidity=None,
        source_timestamp=None,
        source_timestamp_epoch=None,
        captured_at=now,
        raw={},
    )
    with pytest.raises(ControlledApiError) as sensor_error:
        ensure_sensor_available(missing_metrics_snapshot)
    assert sensor_error.value.code == "sensor_unavailable"


def test_latest_weather_keeps_primary_and_external_sensors_independent() -> None:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    captured_at = datetime.now(tz=UTC)

    async def run_test() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with session_factory() as session:
            session.add(
                ExternalWeatherSnapshot(
                    temperature=23,
                    humidity=61,
                    source_timestamp=captured_at,
                    source_timestamp_epoch=100,
                    captured_at=captured_at,
                    raw={},
                )
            )
            await session.commit()

            external_polled = await latest_external_weather({}, session)
            assert external_polled.external_temp == 23
            assert external_polled.external_hum == 61

            legacy_external_only = await latest_weather({}, session)
            assert legacy_external_only.temp is None
            assert legacy_external_only.hum is None
            assert legacy_external_only.external_temp == 23
            assert legacy_external_only.external_hum == 61

            with pytest.raises(ControlledApiError) as exc_info:
                await latest_primary_weather({}, session)
            assert exc_info.value.code == "sensor_unavailable"
            assert exc_info.value.clear_data is True

            await session.execute(delete(ExternalWeatherSnapshot))
            session.add(
                WeatherSnapshot(
                    temperature=18,
                    humidity=45,
                    source_timestamp=captured_at,
                    source_timestamp_epoch=200,
                    captured_at=captured_at,
                    raw={},
                )
            )
            await session.commit()

            primary_polled = await latest_primary_weather({}, session)
            assert primary_polled.temp == 18
            assert primary_polled.hum == 45

            legacy_primary_only = await latest_weather({}, session)
            assert legacy_primary_only.temp == 18
            assert legacy_primary_only.hum == 45
            assert legacy_primary_only.external_temp is None
            assert legacy_primary_only.external_hum is None

            with pytest.raises(ControlledApiError) as exc_info:
                await latest_external_weather({}, session)
            assert exc_info.value.code == "sensor_unavailable"
            assert exc_info.value.clear_data is True

            await session.execute(delete(WeatherSnapshot))
            await session.commit()

            with pytest.raises(ControlledApiError) as exc_info:
                await latest_primary_weather({}, session)
            assert exc_info.value.code == "sensor_unavailable"

            with pytest.raises(HTTPException) as exc_info:
                await latest_weather({}, session)
            assert exc_info.value.status_code == 404

    try:
        asyncio.run(run_test())
    finally:
        asyncio.run(engine.dispose())
