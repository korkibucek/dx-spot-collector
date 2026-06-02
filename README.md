# DX Spot Collector

DX Spot Collector is a containerized Ham Radio DX cluster spot collection system. It connects to multiple public telnet DX cluster sources, parses incoming spots, deduplicates repeated sightings, stores records in PostgreSQL, and exposes search through both an HTTP API and an interactive telnet CLI.

The stack is designed for zero-touch deployment on Ubuntu Server 24.04 and AlmaLinux 10.

## Services

- `collector`: Python asyncio telnet collector with reconnect/backoff and a health endpoint.
- `db`: PostgreSQL 16 with persistent volume, schema initialization, and search indexes.
- `search`: FastAPI HTTP API plus a multi-client telnet CLI on port `5959`.

## Quick Start

```bash
git clone https://github.com/korkibucek/dx-spot-collector.git
cd dx-spot-collector
sudo ./scripts/deploy.sh
```

Useful deployment options:

```bash
sudo ./scripts/deploy.sh --interface 0.0.0.0
sudo ./scripts/deploy.sh --api-port 8080
sudo ./scripts/deploy.sh --cli-port 5959
sudo ./scripts/deploy.sh --rebuild
sudo ./scripts/deploy.sh --status
sudo ./scripts/deploy.sh --logs
```

After deployment:

- API health: `http://<host>:8080/health`
- API docs: `http://<host>:8080/docs`
- Telnet CLI: `telnet <host> 5959`

## Local Tests

```bash
make test
```

The test script creates `.venv`, installs development dependencies, and runs `pytest`.

## Configuration

Copy `.env.example` to `.env` if running manually. The deployment script creates `.env` automatically and generates a database password if one does not exist.

Edit [config/sources.yaml](/opt/dx-spot-collector/config/sources.yaml) to add, remove, disable, or regionalize DX cluster sources. Public DX clusters can change availability; the included list is a practical starter set rather than a guaranteed service catalog.

## API Examples

```bash
curl http://localhost:8080/spots/recent
curl "http://localhost:8080/spots/search?callsign=ZB2TT&since=24h"
curl http://localhost:8080/spots/band/20M
curl "http://localhost:8080/spots/frequency?min=14000&max=14350"
curl http://localhost:8080/stats
```

## CLI Examples

```text
spotdb> RECENT 25
spotdb> FIND ZB2TT
spotdb> FIND SPOTTER EA7XYZ
spotdb> BAND 20M
spotdb> MODE CW
spotdb> FREQ 14000 14350
spotdb> SINCE 1h
spotdb> STATS
spotdb> SOURCES
spotdb> QUIT
```

## Documentation

- [Discovery Report](/opt/dx-spot-collector/docs/DISCOVERY.md)
- [Implementation Plan](/opt/dx-spot-collector/docs/IMPLEMENTATION_PLAN.md)
- [Architecture](/opt/dx-spot-collector/docs/ARCHITECTURE.md)
- [Deployment](/opt/dx-spot-collector/docs/DEPLOYMENT.md)
- [Configuration](/opt/dx-spot-collector/docs/CONFIGURATION.md)
- [API](/opt/dx-spot-collector/docs/API.md)
- [CLI](/opt/dx-spot-collector/docs/CLI.md)
- [Operations](/opt/dx-spot-collector/docs/OPERATIONS.md)
- [Contributing](/opt/dx-spot-collector/CONTRIBUTING.md)

## Current Limitations

- Country, prefix, and continent enrichment is not implemented in version `0.1.0`.
- PostgreSQL schema changes are initialized for new volumes; future production upgrades should add a migration tool.
- Default public cluster nodes are editable operational defaults and should be monitored for reliability.

