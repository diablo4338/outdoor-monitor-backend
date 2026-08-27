"""Async client and response parser for the Prometheus HTTP API."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime

import aiohttp

Number = int | float


@dataclass(frozen=True)
class MetricPoint:
    value: Number | None
    timestamp: datetime | None
    timestamp_epoch: int | None


@dataclass(frozen=True)
class SensorReading:
    temperature: Number | None
    humidity: Number | None
    source_timestamp: datetime | None
    source_timestamp_epoch: int | None
    raw: dict


def _parse_number(value: str) -> Number | None:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if parsed.is_integer():
        return int(parsed)
    return parsed


def _parse_timestamp(value: object) -> datetime | None:
    try:
        return datetime.fromtimestamp(float(value), tz=UTC)
    except (TypeError, ValueError, OSError):
        return None


def _parse_timestamp_epoch(value: object) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError, OSError):
        return None


def _latest_metric_point(payload: dict) -> MetricPoint:
    results = payload.get("data", {}).get("result", [])
    best_ts: datetime | None = None
    best_ts_epoch: int | None = None
    best_value: Number | None = None

    for series in results:
        values = series.get("values") or []
        if not values and series.get("value"):
            values = [series["value"]]

        for raw_ts, raw_value in values[-1:]:
            ts = _parse_timestamp(raw_ts)
            ts_epoch = _parse_timestamp_epoch(raw_ts)
            value = _parse_number(raw_value)
            if ts is None or ts_epoch is None or value is None:
                continue
            if best_ts is None or ts > best_ts:
                best_ts = ts
                best_ts_epoch = ts_epoch
                best_value = value

    return MetricPoint(value=best_value, timestamp=best_ts, timestamp_epoch=best_ts_epoch)


class PrometheusClient:
    def __init__(self, base_url: str, timeout_seconds: float) -> None:
        if not base_url.strip():
            raise ValueError("PROMETHEUS_BASE_URL is required")
        self.base_url = base_url.rstrip("/")
        self.timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    async def _query(self, session: aiohttp.ClientSession, query: str) -> dict:
        async with session.get(
            f"{self.base_url}/api/v1/query",
            params={"query": query},
            timeout=self.timeout,
        ) as response:
            response.raise_for_status()
            return await response.json()

    async def fetch_sensor(self, temp_query: str, humidity_query: str) -> SensorReading | None:
        try:
            async with aiohttp.ClientSession() as session:
                temp_raw = await self._query(session, temp_query)
                humidity_raw = await self._query(session, humidity_query)
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return None

        temp = _latest_metric_point(temp_raw)
        humidity = _latest_metric_point(humidity_raw)
        timestamps = [
            point.timestamp
            for point in (temp, humidity)
            if point.timestamp is not None
        ]
        timestamp_epochs = [
            point.timestamp_epoch
            for point in (temp, humidity)
            if point.timestamp_epoch is not None
        ]

        return SensorReading(
            temperature=temp.value,
            humidity=humidity.value,
            source_timestamp=max(timestamps) if timestamps else None,
            source_timestamp_epoch=max(timestamp_epochs) if timestamp_epochs else None,
            raw=(
                {"temperature": temp_raw, "humidity": humidity_raw}
                if temp.value is not None or humidity.value is not None
                else {}
            ),
        )

    async def fetch_weather(self, temp_query: str, humidity_query: str) -> SensorReading | None:
        return await self.fetch_sensor(temp_query=temp_query, humidity_query=humidity_query)
