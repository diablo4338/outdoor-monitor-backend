# Docker Infrastructure

This directory contains one shared backend image used by the API, worker, migration,
and CLI roles. The Compose file builds it directly from the Git checkout.

## Local environment

Copy `.env.example` to the Git-ignored `.env` file and provide real values. Never add
secrets to `.env.example` or any other tracked file.

```bash
make build
make restart
```

`build` builds the shared `weather-backend:local` image. Build and restart the stack
after backend code changes:

```bash
make restart
```

Important variables:

- `API_PORT` — API port published on the host;
- `DATABASE_URL` — database connection URL;
- `PROMETHEUS_BASE_URL` and `PROMETHEUS_*_QUERY` — metric sources;
- `SENSOR_STALE_AFTER_SECONDS` — maximum source-metric age before the API clears it;
- `JWT_SECRET`, `GOOGLE_CLIENT_IDS`, and `GOOGLE_ALLOWED_EMAILS` — authentication;
- `APP_RELEASES_PATH` — host release directory;
- `APP_PUBLIC_BASE_URL` — public API URL; when empty, it is derived from the request.

By default, Compose mounts `../build/releases` at `/app/releases` as read-only.
`make apk-build` publishes debug APKs directly into this directory. Its API URL uses
the same `API_PORT`; only `APK_API_HOST` differs between an emulator and a phone.

## Portainer Git Stack

Create a Git Stack pointing at this repository and select
`docker/docker-compose.yml` as its Compose path. Portainer builds
`docker/Dockerfile` directly from the checked-out revision; no registry, image
publication, or registry credentials are required.

Every role reuses the same `weather-backend:local` build and selects its process
through Compose `command`. Redeploy the Git Stack after updating its repository
revision to rebuild the application.

For a host that runs both the API and the self-hosted runner, use this layout:

```text
/srv/outdoor-monitor/releases/             # APKs and latest.json; API reads it only
/var/lib/outdoor-monitor-builder/signing/  # keystore and passwords; runner only
```

Configure Compose with:

```dotenv
APP_RELEASES_PATH=/srv/outdoor-monitor/releases
APP_PUBLIC_BASE_URL=https://your-api.example.com
```

Never mount the signing directory into the API container. The complete Android
release process is documented in
[outdoor-monitor-android/README.md](../outdoor-monitor-android/README.md).
