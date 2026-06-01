# Architecture

## Overview

DX Spot Collector is a three-service container stack.

```mermaid
flowchart LR
    A["Public DX cluster telnet sources"] --> B["collector container"]
    B --> C["PostgreSQL database"]
    C --> D["search container"]
    D --> E["HTTP API users"]
    D --> F["Telnet CLI users"]
```

## Major Components

- Collector service: opens persistent telnet sessions to all enabled sources, logs in with a callsign, parses DX spot lines, deduplicates them, and stores canonical records.
- PostgreSQL database: stores deduplicated spots, duplicate source sightings, and parse failures.
- Search service: exposes REST API and telnet CLI backed by PostgreSQL.
- Deployment scripts: install host dependencies, generate configuration, start containers, verify health, and provide operator commands.

## Data Flow

```mermaid
sequenceDiagram
    participant Cluster as DX Cluster
    participant Collector as Collector
    participant DB as PostgreSQL
    participant API as API/CLI
    participant User as User

    Cluster->>Collector: Telnet DX spot line
    Collector->>Collector: Parse, normalize, infer band/mode
    Collector->>Collector: Build dedupe hash
    Collector->>DB: Insert spot or merge duplicate sighting
    User->>API: Search request
    API->>DB: Indexed query
    DB-->>API: Spots/stats
    API-->>User: JSON or tabular CLI response
```

## Control Flow

Collector startup:

1. Load environment settings.
2. Load `config/sources.yaml`.
3. Connect to PostgreSQL.
4. Start one asyncio task per enabled source.
5. Expose `/health` for deployment and monitoring.

Search startup:

1. Load environment settings.
2. Connect to PostgreSQL.
3. Start FastAPI.
4. Start telnet CLI TCP server.
5. Shut down both services gracefully on `SIGINT` or `SIGTERM`.

## External Dependencies

- Public DX cluster telnet hosts from [config/sources.yaml](/opt/dx-spot-collector/config/sources.yaml).
- Docker Engine with Compose plugin.
- PostgreSQL container image.
- Python application dependencies from `pyproject.toml`.

Default source references include DXSpider documentation for telnet connection behavior, HamQTH telnet access, AI3I cluster details, dxc.hamserve.uk, EA7JXH, and JG1VGX public cluster information.

## Configuration Model

Environment variables configure service ports, database credentials, dedupe behavior, query limits, and logging. YAML config defines DX cluster sources.

The deployment script creates `.env` from `.env.example` if missing and avoids deleting or replacing existing config.

## Security Model

- No production secrets are committed.
- Database password is generated during deployment if `.env` is missing.
- PostgreSQL is not published to the host by default.
- API has a simple per-client rate limit.
- Query limits prevent accidental unbounded result sets.
- Containers run the Python service as a non-root user.

This first version does not implement API authentication. Operators should bind to a private interface or place the API behind a trusted reverse proxy if exposed outside a local network.

## Error Handling

- Collector connection failures are logged with source name and exponential backoff.
- Parse failures are written to `parse_failures` when lines resemble DX spots but do not parse.
- CLI invalid commands return help-oriented errors without closing the connection.
- API validation errors return HTTP `400` or FastAPI validation responses.

## Logging

Application logs are JSON-formatted to stdout/stderr for container log collection.

## Deployment Model

Docker Compose starts:

- `db`
- `collector`
- `search`

Containers use restart policies and health checks. Data persists in the `spot-db-data` named volume.

## Future Extension Points

- Prefix/country/continent enrichment.
- ADIF export.
- Web dashboard.
- WebSocket live feed.
- Alerting rules.
- RBN and PSKReporter ingestion.
- Metrics endpoint with Prometheus format.
- Schema migrations with Alembic.

## Known Limitations

- Parser intentionally supports common DX spot formats first and preserves raw lines for future parser improvements.
- Source availability is outside this system's control.
- Migrations are not yet implemented for existing volumes.

