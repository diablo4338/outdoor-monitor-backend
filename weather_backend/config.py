from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ProjectSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "docker/.env"), env_file_encoding="utf-8", extra="ignore")


class DatabaseSettings(ProjectSettings):
    database_url: str = "sqlite+aiosqlite:///./weather.db"


class WorkerSettings(ProjectSettings):
    prometheus_base_url: str = ""
    prometheus_temp_query: str = "esp32_outdoor_sensor_temp[90m]"
    prometheus_humidity_query: str = "esp32_outdoor_sensor_humidity[90m]"
    prometheus_external_temp_query: str = "esp32_outdoor_sensor_external_temp[90m]"
    prometheus_external_humidity_query: str = "esp32_outdoor_sensor_external_humidity[90m]"
    prometheus_timeout_seconds: float = 5.0
    snapshot_interval_seconds: int = 30


class AuthSettings(ProjectSettings):
    jwt_secret: str = Field()
    jwt_issuer: str = "weather-backend"
    jwt_audience: str = "weather-client"
    jwt_expires_minutes: int = 60 * 24 * 30
    google_client_ids: str = ""
    google_allowed_emails: str = ""

    @property
    def google_client_id_list(self) -> list[str]:
        return _split_csv(self.google_client_ids)

    @property
    def google_allowed_email_list(self) -> list[str]:
        return [email.lower() for email in _split_csv(self.google_allowed_emails)]


class ApiSettings(ProjectSettings):
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "*"
    app_releases_dir: str = "/app/releases"
    app_public_base_url: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return _split_csv(self.cors_origins)


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


database_settings = DatabaseSettings()
worker_settings = WorkerSettings()
api_settings = ApiSettings()
