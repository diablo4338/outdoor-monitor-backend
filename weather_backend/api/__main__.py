import uvicorn

from weather_backend.config import api_settings


def main() -> None:
    uvicorn.run(
        "weather_backend.api.application:app",
        host=api_settings.api_host,
        port=api_settings.api_port,
        access_log=False,
    )


if __name__ == "__main__":
    main()
