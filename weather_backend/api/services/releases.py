"""Android release manifest operations."""

import json
from pathlib import Path

from fastapi import HTTPException, Request, status

from weather_backend.config import api_settings


def read_release_manifest(path: Path) -> dict:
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


def release_download_url(request: Request, manifest: dict) -> str:
    route_url = request.url_for(
        "download_app_release",
        version_code=manifest["version_code"],
    )
    if api_settings.app_public_base_url:
        return f"{api_settings.app_public_base_url.rstrip('/')}{route_url.path}"
    return str(route_url)
