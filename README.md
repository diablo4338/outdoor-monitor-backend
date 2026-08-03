# Outdoor Monitor

Outdoor Monitor is a weather monitoring system that uses independent data sources.
Workers collect sensor metrics from Prometheus and store snapshots in the database,
the backend provides an HTTP API, and the Android client displays the latest readings
and checks for application updates.

System components:

- `weather_backend` — HTTP API, authentication, and sensor snapshots;
- `snapshot-worker` — primary sensor data collection;
- `external-snapshot-worker` — independent external sensor data collection;
- `client` — Android application;
- `docker` — local and production infrastructure;
- `alembic` — database migrations.

## Technical documentation

- [Backend and API](weather_backend/README.md)
- [Docker, configuration, and operations](docker/README.md)
- [Android client, debug builds, and release publishing](client/README.md)
