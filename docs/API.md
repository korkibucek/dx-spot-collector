# API

The HTTP API runs from the `search` container. Default port: `8080`.

OpenAPI documentation is available at:

```text
http://<host>:8080/docs
```

## Endpoints

### `GET /health`

Returns API and database health.

### `GET /spots/recent`

Query parameters:

- `limit`
- `offset`

### `GET /spots/search`

Query parameters:

- `callsign`
- `spotter`
- `band`
- `mode`
- `source`
- `since`
- `until`
- `min_frequency`
- `max_frequency`
- `limit`
- `offset`

`since` and `until` accept ISO-8601 timestamps or relative values such as `15m`, `1h`, or `24h`.

### `GET /spots/callsign/{callsign}`

Find spots where the callsign appears as either spotter or spotted station.

### `GET /spots/spotter/{callsign}`

Find spots posted by a spotter callsign.

### `GET /spots/band/{band}`

Find spots by band, for example `20M`.

### `GET /spots/frequency?min=14000&max=14350`

Find spots within a frequency range in kHz.

### `GET /stats`

Returns total counts, recent counts, band counts, source sightings, and parse failure counts.

## Examples

```bash
curl http://localhost:8080/health
curl http://localhost:8080/spots/recent?limit=25
curl "http://localhost:8080/spots/search?callsign=ZB2TT&since=24h"
curl "http://localhost:8080/spots/search?band=20M&mode=FT8&limit=100"
curl "http://localhost:8080/spots/frequency?min=14000&max=14350"
curl http://localhost:8080/stats
```

## Limits

Result limits are clamped to `QUERY_MAX_LIMIT`. API requests are rate-limited per client IP by `API_RATE_LIMIT_PER_MINUTE` unless set to `0`.

