from typing import Any, cast

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from weather_backend.config import api_settings
from weather_backend.api.errors import register_exception_handlers
from weather_backend.api.middleware import AccessLogMiddleware
from weather_backend.api.routers import auth, health, releases, weather


def create_app() -> FastAPI:
    application = FastAPI(title="Smart Watering Weather API", version="2.0.0")
    register_exception_handlers(application)
    add_middleware = cast(Any, application.add_middleware)
    add_middleware(AccessLogMiddleware)
    add_middleware(
        CORSMiddleware,
        allow_origins=api_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(releases.router)
    application.include_router(weather.router)
    return application


app = create_app()
