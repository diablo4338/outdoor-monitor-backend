"""Request and response models for the HTTP API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class WeatherSnapshotOut(BaseModel):
    """Backward-compatible aggregate returned by /api/v1/weather/latest."""

    model_config = ConfigDict(from_attributes=True)

    id: int | None
    temp: float | None
    hum: float | None
    external_hum: float | None
    external_temp: float | None
    metric_timestamp: int | None
    external_metric_timestamp: int | None
    captured_at: datetime | None
    external_captured_at: datetime | None


class PrimaryWeatherSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    temp: float | None
    hum: float | None
    metric_timestamp: int | None
    captured_at: datetime


class ExternalWeatherSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_hum: float | None
    external_temp: float | None
    external_metric_timestamp: int | None
    external_captured_at: datetime


class ApiErrorOut(BaseModel):
    code: str
    message: str
    clear_data: bool = False


class GoogleLoginIn(BaseModel):
    id_token: str


class PasswordLoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AppReleaseOut(BaseModel):
    version_name: str
    version_code: int
    download_url: str
    sha256: str
    size: int
    published_at: datetime
    git_commit: str
