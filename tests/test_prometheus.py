import asyncio
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from weather_backend.collector.prometheus_client import PrometheusClient, SensorReading
from weather_backend.collector.worker import capture_snapshots
from weather_backend.storage.models import Base, ExternalWeatherSnapshot, WeatherSnapshot


def _prometheus_payload(*points: tuple[int, str]) -> dict:
    return {
        "status": "success",
        "data": {
            "result": [
                {
                    "metric": {},
                    "values": [[timestamp, value] for timestamp, value in points],
                }
            ]
        },
    }


def test_prometheus_client_reads_latest_temperature_and_humidity(monkeypatch) -> None:
    async def fake_query(self, session, query: str) -> dict:
        if query == "temp-query":
            return _prometheus_payload((100, "18.5"), (200, "19.25"))
        if query == "humidity-query":
            return _prometheus_payload((150, "43"), (250, "44.5"))
        raise AssertionError(f"unexpected query: {query}")

    monkeypatch.setattr(PrometheusClient, "_query", fake_query)

    async def run_test() -> None:
        client = PrometheusClient(base_url="http://prometheus:9090", timeout_seconds=5)
        reading = await client.fetch_sensor(
            temp_query="temp-query",
            humidity_query="humidity-query",
        )

        assert reading.temperature == 19.25
        assert reading.humidity == 44.5
        assert reading.source_timestamp == datetime.fromtimestamp(250, tz=UTC)
        assert reading.source_timestamp_epoch == 250
        assert reading.raw["temperature"]["status"] == "success"
        assert reading.raw["humidity"]["status"] == "success"

    asyncio.run(run_test())


def test_prometheus_client_distinguishes_empty_metrics_from_unavailable_server(monkeypatch) -> None:
    async def empty_query(self, session, query: str) -> dict:
        return {"status": "success", "data": {"result": []}}

    monkeypatch.setattr(PrometheusClient, "_query", empty_query)

    async def read_empty() -> None:
        client = PrometheusClient(base_url="http://prometheus:9090", timeout_seconds=5)
        reading = await client.fetch_sensor("temp-query", "humidity-query")
        assert reading is not None
        assert reading.raw == {}

    asyncio.run(read_empty())

    async def unavailable_query(self, session, query: str) -> dict:
        raise aiohttp.ClientConnectionError("unavailable")

    monkeypatch.setattr(PrometheusClient, "_query", unavailable_query)

    async def read_unavailable() -> None:
        client = PrometheusClient(base_url="http://prometheus:9090", timeout_seconds=5)
        assert await client.fetch_sensor("temp-query", "humidity-query") is None

    asyncio.run(read_unavailable())


def test_worker_persists_prometheus_readings() -> None:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    class FakePrometheusClient:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str]] = []

        async def fetch_sensor(self, temp_query: str, humidity_query: str) -> SensorReading:
            self.calls.append((temp_query, humidity_query))
            return SensorReading(
                temperature=7.5,
                humidity=81,
                source_timestamp=datetime.fromtimestamp(300, tz=UTC),
                source_timestamp_epoch=300,
                raw={"temperature": {"ok": True}, "humidity": {"ok": True}},
            )

        async def fetch_weather(self, temp_query: str, humidity_query: str) -> SensorReading:
            return await self.fetch_sensor(temp_query, humidity_query)

    async def run_test() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        fake_client = FakePrometheusClient()
        async with session_factory() as session:
            primary, external = await capture_snapshots(session, fake_client)
            assert primary.temperature == 7.5
            assert external.temperature == 7.5

        async with session_factory() as session:
            result = await session.execute(select(ExternalWeatherSnapshot))
            saved = result.scalar_one()
            assert saved.source_timestamp_epoch == 300
            assert saved.raw == {"temperature": {"ok": True}, "humidity": {"ok": True}}

            primary_result = await session.execute(select(WeatherSnapshot))
            assert primary_result.scalar_one().humidity == 81

        assert fake_client.calls == [
            (
                "esp32_outdoor_sensor_temp[90m]",
                "esp32_outdoor_sensor_humidity[90m]",
            ),
            (
                "esp32_outdoor_sensor_external_temp[90m]",
                "esp32_outdoor_sensor_external_humidity[90m]",
            )
        ]

    try:
        asyncio.run(run_test())
    finally:
        asyncio.run(engine.dispose())
import aiohttp
