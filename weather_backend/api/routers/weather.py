from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from weather_backend.api.schemas import (
    ApiErrorOut,
    ExternalWeatherSnapshotOut,
    PrimaryWeatherSnapshotOut,
    WeatherSnapshotOut,
)
from weather_backend.api.services.weather import (
    ensure_sensor_available,
    latest_external_snapshot,
    latest_primary_snapshot,
    weather_snapshot_out,
)
from weather_backend.auth.service import get_current_user
from weather_backend.storage.database import get_session

router = APIRouter(prefix="/api/v1/weather", tags=["weather"])


@router.get(
    "/primary/latest",
    response_model=PrimaryWeatherSnapshotOut,
    responses={status.HTTP_400_BAD_REQUEST: {"model": ApiErrorOut}},
)
async def latest_primary_weather(
    _: Annotated[dict, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PrimaryWeatherSnapshotOut:
    snapshot = await latest_primary_snapshot(session)
    ensure_sensor_available(snapshot)
    assert snapshot is not None
    return PrimaryWeatherSnapshotOut(
        id=snapshot.id,
        temp=snapshot.temperature,
        hum=snapshot.humidity,
        metric_timestamp=snapshot.source_timestamp_epoch,
        captured_at=snapshot.captured_at,
    )


@router.get("/latest", response_model=WeatherSnapshotOut, deprecated=True)
async def latest_weather(
    _: Annotated[dict, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> WeatherSnapshotOut:
    """Return the pre-device-split response for older application versions."""
    snapshot = await latest_primary_snapshot(session)
    external_snapshot = await latest_external_snapshot(session)
    if snapshot is None and external_snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No weather snapshots have been captured yet",
        )
    return weather_snapshot_out(snapshot, external_snapshot)


@router.get(
    "/external/latest",
    response_model=ExternalWeatherSnapshotOut,
    responses={status.HTTP_400_BAD_REQUEST: {"model": ApiErrorOut}},
)
async def latest_external_weather(
    _: Annotated[dict, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ExternalWeatherSnapshotOut:
    snapshot = await latest_external_snapshot(session)
    ensure_sensor_available(snapshot)
    assert snapshot is not None
    return ExternalWeatherSnapshotOut(
        id=snapshot.id,
        external_temp=snapshot.temperature,
        external_hum=snapshot.humidity,
        external_metric_timestamp=snapshot.source_timestamp_epoch,
        external_captured_at=snapshot.captured_at,
    )
