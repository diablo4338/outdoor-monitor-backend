from time import perf_counter

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from weather_backend.api.errors import ControlledApiError
from weather_backend.api.request_timing import record_request_timing
from weather_backend.api.schemas import WeatherSnapshotOut
from weather_backend.storage.models import ExternalWeatherSnapshot, WeatherSnapshot


async def latest_external_snapshot(
    session: AsyncSession,
) -> ExternalWeatherSnapshot | None:
    started_at = perf_counter()
    result = await session.execute(
        select(ExternalWeatherSnapshot)
        .order_by(desc(ExternalWeatherSnapshot.captured_at))
        .limit(1)
    )
    record_request_timing("external_snapshot_db", (perf_counter() - started_at) * 1000)
    return result.scalar_one_or_none()


async def latest_primary_snapshot(
    session: AsyncSession,
) -> WeatherSnapshot | None:
    started_at = perf_counter()
    result = await session.execute(
        select(WeatherSnapshot)
        .order_by(desc(WeatherSnapshot.captured_at))
        .limit(1)
    )
    record_request_timing("primary_snapshot_db", (perf_counter() - started_at) * 1000)
    return result.scalar_one_or_none()


def ensure_sensor_available(
    snapshot: WeatherSnapshot | ExternalWeatherSnapshot | None,
) -> None:
    if snapshot is not None and snapshot.raw is None:
        raise ControlledApiError(
            code="metrics_server_unavailable",
            message="Сервер с метриками не отвечает.",
            clear_data=True,
        )
    if snapshot is None or snapshot.temperature is None or snapshot.humidity is None:
        raise ControlledApiError(
            code="sensor_unavailable",
            message="Датчик не отвечает. Замените батарейки.",
            clear_data=True,
        )


def weather_snapshot_out(
    snapshot: WeatherSnapshot | None,
    external_snapshot: ExternalWeatherSnapshot | None,
) -> WeatherSnapshotOut:
    return WeatherSnapshotOut(
        id=snapshot.id if snapshot is not None else None,
        temp=snapshot.temperature if snapshot is not None else None,
        hum=snapshot.humidity if snapshot is not None else None,
        external_hum=external_snapshot.humidity if external_snapshot is not None else None,
        external_temp=external_snapshot.temperature if external_snapshot is not None else None,
        metric_timestamp=snapshot.source_timestamp_epoch if snapshot is not None else None,
        external_metric_timestamp=(
            external_snapshot.source_timestamp_epoch if external_snapshot is not None else None
        ),
        captured_at=snapshot.captured_at if snapshot is not None else None,
        external_captured_at=(
            external_snapshot.captured_at if external_snapshot is not None else None
        ),
    )
