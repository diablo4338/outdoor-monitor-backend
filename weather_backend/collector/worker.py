import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from weather_backend.config import worker_settings
from weather_backend.collector.prometheus_client import PrometheusClient
from weather_backend.storage.database import SessionLocal
from weather_backend.storage.models import ExternalWeatherSnapshot, WeatherSnapshot

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


async def capture_snapshots(
    session: AsyncSession,
    client: PrometheusClient,
) -> tuple[WeatherSnapshot, ExternalWeatherSnapshot]:
    primary_reading, external_reading = await asyncio.gather(
        client.fetch_weather(
            temp_query=worker_settings.prometheus_temp_query,
            humidity_query=worker_settings.prometheus_humidity_query,
        ),
        client.fetch_sensor(
            temp_query=worker_settings.prometheus_external_temp_query,
            humidity_query=worker_settings.prometheus_external_humidity_query,
        ),
    )
    captured_at = datetime.now(tz=UTC)
    primary_snapshot = WeatherSnapshot(
        temperature=primary_reading.temperature if primary_reading else None,
        humidity=primary_reading.humidity if primary_reading else None,
        source_timestamp=primary_reading.source_timestamp if primary_reading else None,
        source_timestamp_epoch=primary_reading.source_timestamp_epoch if primary_reading else None,
        captured_at=captured_at,
        raw=primary_reading.raw if primary_reading else None,
    )
    external_snapshot = ExternalWeatherSnapshot(
        temperature=external_reading.temperature if external_reading else None,
        humidity=external_reading.humidity if external_reading else None,
        source_timestamp=external_reading.source_timestamp if external_reading else None,
        source_timestamp_epoch=external_reading.source_timestamp_epoch if external_reading else None,
        captured_at=captured_at,
        raw=external_reading.raw if external_reading else None,
    )
    session.add_all((primary_snapshot, external_snapshot))
    await session.commit()
    await session.refresh(primary_snapshot)
    await session.refresh(external_snapshot)
    return primary_snapshot, external_snapshot


def _snapshot_log_values(snapshot: WeatherSnapshot | ExternalWeatherSnapshot) -> tuple:
    return (
        snapshot.id,
        snapshot.temperature,
        snapshot.humidity,
        snapshot.source_timestamp,
    )


async def run_forever() -> None:
    client = PrometheusClient(
        base_url=worker_settings.prometheus_base_url,
        timeout_seconds=worker_settings.prometheus_timeout_seconds,
    )

    while True:
        try:
            async with SessionLocal() as session:
                primary, external = await capture_snapshots(session, client)
                logger.info(
                    "captured snapshots primary=(id=%s temp=%s hum=%s source_timestamp=%s) "
                    "external=(id=%s temp=%s hum=%s source_timestamp=%s)",
                    *_snapshot_log_values(primary),
                    *_snapshot_log_values(external),
                )
        except Exception:
            logger.exception("failed to capture weather snapshot")

        await asyncio.sleep(worker_settings.snapshot_interval_seconds)


if __name__ == "__main__":
    asyncio.run(run_forever())
