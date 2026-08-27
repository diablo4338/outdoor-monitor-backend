from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse

from weather_backend.config import api_settings
from weather_backend.api.schemas import AppReleaseOut
from weather_backend.api.services.releases import read_release_manifest, release_download_url

router = APIRouter(prefix="/api/v1/app", tags=["application releases"])


@router.get("/latest", response_model=AppReleaseOut)
async def latest_app_release(request: Request) -> AppReleaseOut:
    manifest = read_release_manifest(Path(api_settings.app_releases_dir) / "latest.json")
    return AppReleaseOut(**manifest, download_url=release_download_url(request, manifest))


@router.get("/releases/{version_code}/download", name="download_app_release")
async def download_app_release(version_code: int) -> FileResponse:
    release_dir = Path(api_settings.app_releases_dir) / str(version_code)
    manifest = read_release_manifest(release_dir / "manifest.json")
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
