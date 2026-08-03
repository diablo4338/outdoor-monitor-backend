# Outdoor Monitor Backend

Backend service for an outdoor weather monitoring system. It collects temperature
and humidity metrics from sensors through Prometheus, stores periodic snapshots,
and provides an authenticated HTTP API for client applications.

The primary Android client is maintained in a separate repository and displays the
latest readings from the connected sensors.

## How it works

1. Outdoor sensors publish their measurements to Prometheus.
2. Background workers periodically query Prometheus and store sensor snapshots.
3. The backend exposes the collected data through an authenticated JSON API.
4. The Android application consumes the API and presents the current readings.

## Run

Create `docker/.env` from `docker/.env.example`, change secrets and Google OAuth client IDs, then run:

```bash
make local-up
```

Docker files live in `docker/`:

- `docker/Dockerfile.api`
- `docker/Dockerfile.worker`
- `docker/Dockerfile.migrate`
- `docker/Dockerfile.cli`
- `docker/docker-compose.yml`
- `docker/docker-compose.build.yml`
- `docker/docker-compose.local.yml`

`make local-up` builds images tagged `weather-backend-*:local`, never pulls
application images from a registry, and passes `docker/.env` to every service.
The local stack uses the separate `weather-local` Compose project:

```bash
make local-ps
make local-logs
make local-cli
make local-down
```

For Portainer, deploy `docker/docker-compose.yml` as the stack compose file. It contains only runtime image references and no build sections.
Set image variables in `docker/.env` or Portainer stack variables, for example:

```env
REGISTRY_LOGIN=team
IMAGE_NAME=weather-backend
TAG=1.0.0
```

The compose file builds image names from `REGISTRY_LOGIN` and `IMAGE_NAME`, then appends service suffixes: `-api`, `-worker`, `-migrate`, `-cli`.

Services:

- `weather-data` Docker volume stores the SQLite database file at `/app/data/weather.db`.
- `migrate` applies Alembic migrations before app services start.
- `snapshot-worker` reads Prometheus every `SNAPSHOT_INTERVAL_SECONDS` seconds and writes snapshots.
- `external-snapshot-worker` reads external sensor metrics every
  `EXTERNAL_SNAPSHOT_INTERVAL_SECONDS` seconds and writes external snapshots.
- `api` exposes HTTP JSON API on `API_PORT`.
- `cli` stays idle for Portainer Console access and manages password-auth users.

Manage users through Portainer:

1. Open the deployed stack.
2. Open the `cli` container.
3. Open Console.
4. Run one of these commands:

```bash
python -m cli
python -m cli add alice
python -m cli list
python -m cli delete alice
```

Manage users locally:

```bash
make cli
```

Or run a direct command:

```bash
docker compose --env-file docker/.env -f docker/docker-compose.yml exec cli python -m cli add alice
docker compose --env-file docker/.env -f docker/docker-compose.yml exec cli python -m cli list
docker compose --env-file docker/.env -f docker/docker-compose.yml exec cli python -m cli delete alice
```

Build and publish service images:

```bash
make publish REGISTRY_LOGIN=team IMAGE_NAME=weather-backend TAG=1.0.0
```

Run from already published images:

```bash
make pull
make up
```

Run backend tests:

```bash
pip install -r requirements-dev.txt
make test
```

Use `make test PYTHON=/path/to/python` if the virtualenv is elsewhere.

## API

- `GET /health`
- `POST /auth/google` with body `{"id_token":"..."}` returns backend JWT.
- `POST /auth/password` with body `{"username":"...","password":"..."}` returns backend JWT.
- `POST /auth/logout` requires `Authorization: Bearer <jwt>` and revokes the current token.
- `GET /api/v1/weather/latest` requires `Authorization: Bearer <jwt>` and returns the latest primary snapshot with `temp`/`hum`
  and the latest external sensor snapshot as `external_temp`/`external_hum`. `captured_at` and
  `external_captured_at` identify snapshot records and determine which records are latest.
  `metric_timestamp` and `external_metric_timestamp` are optional source metadata intended only
  for display.
- `GET /api/v1/app/latest` publicly returns the published Android version, checksum, size, and download URL.
- `GET /api/v1/app/releases/{version_code}/download` publicly returns the signed APK.

Set `APP_RELEASES_PATH` to the host release directory. For a host that also runs the
self-hosted builder, use `/srv/outdoor-monitor/releases`. Compose mounts only this
directory read-only at `/app/releases`; keep signing keys outside it, for example in
`/var/lib/outdoor-monitor-builder/signing`.

## Android

The app has two API environments:

- `DEBUG_API_BASE_URL`
- `RELEASE_API_BASE_URL`

The app reads build values from `MyApplication/local.properties`, environment variables, or `-P...` Gradle properties. `local.properties` is ignored by git. See `MyApplication/local.properties.example`.

```bash
./gradlew assembleDebug \
  -PDEBUG_API_BASE_URL=http://your-backend-host:8000 \
  -PRELEASE_API_BASE_URL=https://your-api-domain \
  -PGOOGLE_WEB_CLIENT_ID=your-google-client-id \
  -PPOLL_INTERVAL_SECONDS=10
```

Allowed Google accounts are enforced only by the backend with `GOOGLE_ALLOWED_EMAILS`.
