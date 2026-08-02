import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from weather_backend.config import worker_settings
from weather_backend.database import SessionLocal
from weather_backend.models import ExternalWeatherSnapshot
from weather_backend.prometheus import PrometheusClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


async def capture_snapshot(
    session: AsyncSession,
    client: PrometheusClient,
) -> ExternalWeatherSnapshot:
    reading = await client.fetch_sensor(
        temp_query=worker_settings.prometheus_external_temp_query,
        humidity_query=worker_settings.prometheus_external_humidity_query,
    )
    snapshot = ExternalWeatherSnapshot(
        temperature=reading.temperature,
        humidity=reading.humidity,
        source_timestamp=reading.source_timestamp,
        source_timestamp_epoch=reading.source_timestamp_epoch,
        captured_at=datetime.now(tz=UTC),
        raw=reading.raw,
    )
    session.add(snapshot)
    await session.commit()
    await session.refresh(snapshot)
    return snapshot


async def run_forever() -> None:
    client = PrometheusClient(
        base_url=worker_settings.prometheus_base_url,
        timeout_seconds=worker_settings.prometheus_timeout_seconds,
    )

    while True:
        try:
            async with SessionLocal() as session:
                snapshot = await capture_snapshot(session, client)
                logger.info(
                    "captured external weather snapshot id=%s temp=%s hum=%s source_timestamp=%s",
                    snapshot.id,
                    snapshot.temperature,
                    snapshot.humidity,
                    snapshot.source_timestamp,
                )
        except Exception:
            logger.exception("failed to capture external weather snapshot")

        await asyncio.sleep(worker_settings.external_snapshot_interval_seconds)


if __name__ == "__main__":
    asyncio.run(run_forever())
