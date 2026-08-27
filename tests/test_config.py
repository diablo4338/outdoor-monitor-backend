import os
from pathlib import Path
import subprocess
import sys

import pytest
from pydantic import ValidationError

from weather_backend.config import AuthSettings, DatabaseSettings, WorkerSettings


def test_non_api_settings_do_not_require_jwt_secret() -> None:
    database_settings = DatabaseSettings(_env_file=None)
    worker_settings = WorkerSettings(_env_file=None)

    assert database_settings.database_url == "sqlite+aiosqlite:///./weather.db"
    assert worker_settings.snapshot_interval_seconds == 30


def test_auth_settings_require_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ValidationError, match="jwt_secret"):
        AuthSettings(_env_file=None)


def test_auth_cli_import_does_not_require_jwt_secret(tmp_path: Path) -> None:
    project_root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.pop("JWT_SECRET", None)
    environment["PYTHONPATH"] = str(project_root)
    environment["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

    result = subprocess.run(
        [sys.executable, "-c", "import weather_backend.auth.cli"],
        cwd=tmp_path,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
