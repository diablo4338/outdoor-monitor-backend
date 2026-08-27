# Outdoor Monitor Backend

The backend stores snapshots from the primary and external sensors and provides them
to the Android client. One worker collects both metric sets from Prometheus each cycle.

## Components

- `api` — FastAPI application, authentication, weather data, and APK distribution;
- `snapshot-worker` — primary and external sensor metrics polling;
- `migrate` — Alembic migration runner;
- `cli` — password-authentication user management.

## Package structure

```text
weather_backend/
├── api/        # FastAPI application, routers, middleware, DTOs, API services
├── auth/       # OAuth/JWT, password hashing, and user-management CLI
├── collector/  # Prometheus HTTP client and snapshot worker
├── storage/    # SQLAlchemy sessions, models, and Alembic migrations
└── config.py   # shared process configuration
```

The API process entrypoint is `python -m weather_backend.api`. The snapshot worker
entrypoint is `weather_backend.collector.worker`, and database migrations live next
to the persistence code under `weather_backend/storage/migrations`.

## API

- `GET /health` — API health status;
- `POST /auth/google` — exchanges a Google ID token for a backend JWT;
- `POST /auth/password` — authenticates with a username and password;
- `POST /auth/logout` — revokes the current JWT;
- `GET /api/v1/weather/primary/latest` — latest primary-sensor data; requires a JWT;
- `GET /api/v1/weather/external/latest` — latest external-sensor data; requires a JWT;
- `GET /api/v1/weather/latest` — deprecated backward-compatible aggregate for older clients; requires a JWT;
- `GET /api/v1/app/latest` — latest Android application release metadata;
- `GET /api/v1/app/releases/{version_code}/download` — downloads an APK.

`captured_at` and `external_captured_at` identify the latest stored snapshots.
`metric_timestamp` and `external_metric_timestamp` contain source metric timestamps
and are intended only for display.

If Prometheus returns no complete sensor reading for the configured query window,
its endpoint returns HTTP 400 with a controlled error:

```json
{"code":"sensor_unavailable","message":"Датчик не отвечает. Замените батарейки.","clear_data":true}
```

If Prometheus cannot be reached, the worker stores an unavailable snapshot and
continues polling. The API reports that transport failure separately:

```json
{"code":"metrics_server_unavailable","message":"Сервер с метриками не отвечает.","clear_data":true}
```

Clients should display `message`; `clear_data` tells them whether cached readings
must be removed from the screen.

## Development and tests

From the project root:

```bash
pip install -r requirements-dev.txt
make test
```

If the virtual environment is located elsewhere:

```bash
make test PYTHON=/path/to/python
```

The local Docker stack and environment variables are documented in
[docker/README.md](../docker/README.md).

## User management

For the local stack:

```bash
make local-cli
```

Inside the CLI container:

```bash
python -m weather_backend.auth.cli
python -m weather_backend.auth.cli add alice
python -m weather_backend.auth.cli list
python -m weather_backend.auth.cli delete alice
```
