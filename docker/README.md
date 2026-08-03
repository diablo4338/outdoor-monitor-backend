# Docker Infrastructure

This directory contains the API, worker, migration, and CLI images, along with the
base Compose file and its local override.

## Local environment

Copy `.env.example` to the Git-ignored `.env` file and provide real values. Never add
secrets to `.env.example` or any other tracked file.

```bash
make local-up
make local-ps
make local-logs
make local-down
```

`local-up` builds the `weather-backend-*:local` images and starts the separate
`weather-local` Compose project. Rebuild the stack after backend code changes:

```bash
make local-restart
```

Important variables:

- `API_PORT` — API port published on the host;
- `DATABASE_URL` — database connection URL;
- `PROMETHEUS_BASE_URL` and `PROMETHEUS_*_QUERY` — metric sources;
- `JWT_SECRET`, `GOOGLE_CLIENT_IDS`, and `GOOGLE_ALLOWED_EMAILS` — authentication;
- `APP_RELEASES_PATH` — host release directory;
- `APP_PUBLIC_BASE_URL` — public API URL; when empty, it is derived from the request.

By default, Compose mounts `../build/releases` at `/app/releases` as read-only.
`make apk-local-build` publishes local APKs directly into this directory.

## Production

Build and publish the service images:

```bash
make publish REGISTRY_LOGIN=team IMAGE_NAME=weather-backend TAG=1.0.0
```

Run previously published images:

```bash
make pull
make up
```

Portainer uses `docker-compose.yml` without build sections. Image names are assembled
from `REGISTRY_LOGIN`, `IMAGE_NAME`, and the `-api`, `-worker`, `-migrate`, and `-cli`
suffixes.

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
release process is documented in [client/README.md](../client/README.md).
