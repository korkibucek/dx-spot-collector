# Implementation Plan

## Chosen Stack

- Language: Python 3.12.
- Collector runtime: `asyncio` telnet connections, one task per cluster source.
- API: FastAPI with generated OpenAPI docs.
- CLI: custom asyncio TCP line server compatible with telnet clients.
- Database: PostgreSQL 16.
- Orchestration: Docker Compose.

## Database Choice

PostgreSQL was selected over MongoDB and TimescaleDB for the first version.

Reasons:

- Strong unique constraints for deduplication.
- Good time-based, callsign, frequency, band, mode, and array indexes.
- Straightforward container deployment and backup tooling.
- JSONB support for future semi-structured metadata.
- Lower operational complexity than adding TimescaleDB before retention/partitioning needs are proven.

TimescaleDB remains a reasonable future option if write volume or retention requirements grow.

## Container Design

- `db`: PostgreSQL with persistent named volume and initialization SQL.
- `collector`: connects to configured telnet sources, parses spots, deduplicates, stores data, and exposes `/health` on port `8081`.
- `search`: runs FastAPI on `8080` and telnet CLI on `5959` from one clean asyncio process.

## Data Model

Primary table:

- `spots`: one canonical deduplicated spot per dedupe hash.

Related tables:

- `spot_source_sightings`: records per-source sightings and duplicate counts.
- `parse_failures`: stores malformed DX-looking lines for operational review.

The canonical spot preserves the first raw line, normalized fields, and all source names seen for that deduped event.

## Deduplication Design

The dedupe hash uses:

- normalized spotter callsign
- normalized spotted callsign
- rounded frequency
- configurable time bucket
- detected mode if present

The default time bucket is 60 seconds and the default frequency rounding is `0.1 kHz`.

PostgreSQL enforces uniqueness with `spots.dedupe_hash UNIQUE`. On duplicate insert, the source list is merged and the per-source sighting counter is updated.

## Deployment Design

`scripts/deploy.sh`:

- validates Ubuntu 24.04 or AlmaLinux 10
- installs Docker and Compose support
- creates `.env` with a generated database password if missing
- applies selected interface/API/CLI port overrides without silently overwriting config
- builds and starts the stack
- checks health endpoints
- prints connection details

`scripts/uninstall.sh` stops containers and preserves data unless `--purge-data` is used.

## Testing Strategy

Initial tests cover:

- DX cluster spot parsing
- mode and band inference
- dedupe hash stability and bucket behavior
- YAML source config loading
- telnet CLI command parsing and result formatting
- FastAPI endpoint behavior against a fake database

Integration tests against real public clusters are intentionally not part of default CI because they depend on external network availability.

