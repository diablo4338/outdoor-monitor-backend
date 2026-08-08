# Outdoor Monitor Backend

The backend stores independent snapshots from the primary and external sensors and
provides them to the Android client. A failure in one source does not stop the other
worker or invalidate the latest valid data from the other sensor.

## Components

- `api` — FastAPI application, authentication, weather data, and APK distribution;
- `snapshot-worker` — primary sensor metrics polling;
- `external-snapshot-worker` — independent external sensor metrics polling;
- `migrate` — Alembic migration runner;
- `cli` — password-authentication user management.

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
python -m cli
python -m cli add alice
python -m cli list
python -m cli delete alice
```
