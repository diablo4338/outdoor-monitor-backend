from datetime import datetime

from pydantic import BaseModel, ConfigDict


class WeatherSnapshotOut(BaseModel):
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
