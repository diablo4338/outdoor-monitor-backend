import hashlib
import json

from fastapi.testclient import TestClient

from weather_backend.api.application import app
from weather_backend.config import api_settings


def test_latest_release_and_apk_download(tmp_path, monkeypatch) -> None:
    apk = b"signed-apk-content"
    version_code = 17
    filename = "outdoor-monitor-1.2.3-17.apk"
    release_dir = tmp_path / str(version_code)
    release_dir.mkdir()
    (release_dir / filename).write_bytes(apk)
    manifest = {
        "version_name": "1.2.3",
        "version_code": version_code,
        "filename": filename,
        "sha256": hashlib.sha256(apk).hexdigest(),
        "size": len(apk),
        "published_at": "2026-08-03T12:00:00Z",
        "git_commit": "abc123",
    }
    manifest_json = json.dumps(manifest)
    (release_dir / "manifest.json").write_text(manifest_json, encoding="utf-8")
    (tmp_path / "latest.json").write_text(manifest_json, encoding="utf-8")
    monkeypatch.setattr(api_settings, "app_releases_dir", str(tmp_path))

    with TestClient(app) as client:
        latest = client.get("/api/v1/app/latest")
        assert latest.status_code == 200
        assert latest.json() == {
            "version_name": "1.2.3",
            "version_code": version_code,
            "download_url": (
                f"http://testserver/api/v1/app/releases/{version_code}/download"
            ),
            "sha256": manifest["sha256"],
            "size": len(apk),
            "published_at": "2026-08-03T12:00:00Z",
            "git_commit": "abc123",
        }

        download = client.get(latest.json()["download_url"])
        assert download.status_code == 200
        assert download.content == apk
        assert download.headers["content-type"] == "application/vnd.android.package-archive"
        assert filename in download.headers["content-disposition"]


def test_latest_release_is_404_without_published_manifest(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(api_settings, "app_releases_dir", str(tmp_path))

    with TestClient(app) as client:
        response = client.get("/api/v1/app/latest")

    assert response.status_code == 404
    assert response.json()["detail"] == "Application release is not available"
