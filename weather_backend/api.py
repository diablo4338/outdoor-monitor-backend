import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, cast

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from weather_backend.config import api_settings
from weather_backend.database import get_session
from weather_backend.models import ExternalWeatherSnapshot, RevokedToken, WeatherSnapshot
from weather_backend.schemas import (
    AppReleaseOut,
    ApiErrorOut,
    ExternalWeatherSnapshotOut,
    GoogleLoginIn,
    PasswordLoginIn,
    PrimaryWeatherSnapshotOut,
    TokenOut,
    WeatherSnapshotOut,
)
from weather_backend.security import (
    bearer_scheme,
    create_access_token,
    decode_bearer_credentials,
    ensure_token_not_revoked,
    get_current_user,
    token_expiration,
    token_subject,
    verify_password_credentials,
    verify_google_id_token,
)

app = FastAPI(title="Smart Watering Weather API", version="2.0.0")


class ControlledApiError(Exception):
    def __init__(self, *, code: str, message: str, clear_data: bool) -> None:
        self.code = code
        self.message = message
        self.clear_data = clear_data


@app.exception_handler(ControlledApiError)
async def controlled_api_error_handler(
    _: Request,
    error: ControlledApiError,
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "code": error.code,
            "message": error.message,
            "clear_data": error.clear_data,
        },
    )

app.add_middleware(
    # Starlette's factory protocol declares ``app`` as positional-only, while
    # CORSMiddleware accepts it as a regular positional argument.
    cast(Any, CORSMiddleware),
    allow_origins=api_settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _read_release_manifest(path: Path) -> dict:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application release is not available",
        ) from exc

    required = {
        "version_name": str,
        "version_code": int,
        "filename": str,
        "sha256": str,
        "size": int,
        "published_at": str,
        "git_commit": str,
    }
    if any(not isinstance(manifest.get(key), expected) for key, expected in required.items()):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Application release manifest is invalid",
        )
    if Path(manifest["filename"]).name != manifest["filename"]:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Application release manifest is invalid",
        )
    return manifest


def _release_out(request: Request, manifest: dict) -> AppReleaseOut:
    route_url = request.url_for(
        "download_app_release",
        version_code=manifest["version_code"],
    )
    download_url = (
        f"{api_settings.app_public_base_url.rstrip('/')}{route_url.path}"
        if api_settings.app_public_base_url
        else str(route_url)
    )
    return AppReleaseOut(
        version_name=manifest["version_name"],
        version_code=manifest["version_code"],
        download_url=download_url,
        sha256=manifest["sha256"],
        size=manifest["size"],
        published_at=manifest["published_at"],
        git_commit=manifest["git_commit"],
    )


async def _latest_external_snapshot(
    session: AsyncSession,
) -> ExternalWeatherSnapshot | None:
    result = await session.execute(
        select(ExternalWeatherSnapshot)
        .order_by(desc(ExternalWeatherSnapshot.captured_at))
        .limit(1)
    )
    return result.scalar_one_or_none()


async def _latest_primary_snapshot(
    session: AsyncSession,
) -> WeatherSnapshot | None:
    result = await session.execute(
        select(WeatherSnapshot)
        .order_by(desc(WeatherSnapshot.captured_at))
        .limit(1)
    )
    return result.scalar_one_or_none()


def _ensure_sensor_available(
    snapshot: WeatherSnapshot | ExternalWeatherSnapshot | None,
) -> None:
    now_timestamp = datetime.now(tz=UTC).timestamp()
    if snapshot is not None and snapshot.raw is None:
        raise ControlledApiError(
            code="metrics_server_unavailable",
            message="Сервер с метриками не отвечает.",
            clear_data=True,
        )
    source_timestamp = snapshot.source_timestamp if snapshot is not None else None
    is_stale = source_timestamp is None or (
        now_timestamp - source_timestamp.timestamp()
        > api_settings.sensor_stale_after_seconds
    )
    if (
        snapshot is None
        or snapshot.temperature is None
        or snapshot.humidity is None
        or is_stale
    ):
        raise ControlledApiError(
            code="sensor_unavailable",
            message="Датчик не отвечает. Замените батарейки.",
            clear_data=True,
        )


def _weather_snapshot_out(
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


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/v1/app/latest", response_model=AppReleaseOut)
async def latest_app_release(request: Request) -> AppReleaseOut:
    manifest = _read_release_manifest(Path(api_settings.app_releases_dir) / "latest.json")
    return _release_out(request, manifest)


@app.get("/api/v1/app/releases/{version_code}/download", name="download_app_release")
async def download_app_release(version_code: int) -> FileResponse:
    release_dir = Path(api_settings.app_releases_dir) / str(version_code)
    manifest = _read_release_manifest(release_dir / "manifest.json")
    if manifest["version_code"] != version_code:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application release is not available",
        )
    apk_path = release_dir / manifest["filename"]
    if not apk_path.is_file() or apk_path.stat().st_size != manifest["size"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Application release is not available",
        )
    return FileResponse(
        apk_path,
        media_type="application/vnd.android.package-archive",
        filename=manifest["filename"],
    )


@app.post("/auth/google", response_model=TokenOut)
async def login_with_google(payload: GoogleLoginIn) -> TokenOut:
    user_info = verify_google_id_token(payload.id_token)
    token, expires_in = create_access_token(
        subject=user_info["sub"],
        email=user_info.get("email"),
    )
    return TokenOut(access_token=token, expires_in=expires_in)


@app.post("/auth/password", response_model=TokenOut)
async def login_with_password(
    payload: PasswordLoginIn,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenOut:
    user_info = await verify_password_credentials(session, payload.username, payload.password)
    token, expires_in = create_access_token(
        subject=user_info["sub"],
        email=user_info.get("email"),
    )
    return TokenOut(access_token=token, expires_in=expires_in)


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    payload = decode_bearer_credentials(credentials)
    await ensure_token_not_revoked(session, payload)
    session.add(
        RevokedToken(
            jti=payload["jti"],
            subject=token_subject(payload),
            expires_at=token_expiration(payload),
        )
    )
    await session.commit()


@app.get(
    "/api/v1/weather/primary/latest",
    response_model=PrimaryWeatherSnapshotOut,
    responses={status.HTTP_400_BAD_REQUEST: {"model": ApiErrorOut}},
)
async def latest_primary_weather(
    _: Annotated[dict, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PrimaryWeatherSnapshotOut:
    snapshot = await _latest_primary_snapshot(session)
    _ensure_sensor_available(snapshot)
    assert snapshot is not None
    return PrimaryWeatherSnapshotOut(
        id=snapshot.id,
        temp=snapshot.temperature,
        hum=snapshot.humidity,
        metric_timestamp=snapshot.source_timestamp_epoch,
        captured_at=snapshot.captured_at,
    )


@app.get(
    "/api/v1/weather/latest",
    response_model=WeatherSnapshotOut,
    deprecated=True,
)
async def latest_weather(
    _: Annotated[dict, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> WeatherSnapshotOut:
    """Return the pre-device-split response for older application versions."""
    snapshot = await _latest_primary_snapshot(session)
    external_snapshot = await _latest_external_snapshot(session)
    if snapshot is None and external_snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No weather snapshots have been captured yet",
        )
    return _weather_snapshot_out(snapshot, external_snapshot)


@app.get(
    "/api/v1/weather/external/latest",
    response_model=ExternalWeatherSnapshotOut,
    responses={status.HTTP_400_BAD_REQUEST: {"model": ApiErrorOut}},
)
async def latest_external_weather(
    _: Annotated[dict, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> ExternalWeatherSnapshotOut:
    snapshot = await _latest_external_snapshot(session)
    _ensure_sensor_available(snapshot)
    assert snapshot is not None
    return ExternalWeatherSnapshotOut(
        id=snapshot.id,
        external_temp=snapshot.temperature,
        external_hum=snapshot.humidity,
        external_metric_timestamp=snapshot.source_timestamp_epoch,
        external_captured_at=snapshot.captured_at,
    )
