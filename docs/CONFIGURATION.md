# Configuration

## Environment Variables

`.env.example` documents all supported environment variables.

Important settings:

- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`: PostgreSQL credentials.
- `COLLECTOR_CALLSIGN`: callsign sent to telnet clusters during login. Default: `ZB2TT`.
- `SOURCES_FILE`: source config path inside containers. Default: `/app/config/sources.yaml`.
- `DEDUPE_WINDOW_SECONDS`: time bucket for dedupe hash. Default: `60`.
- `DEDUPE_FREQUENCY_ROUND_KHZ`: frequency rounding for dedupe hash. Default: `0.1`.
- `API_PORT`: HTTP API port. Default: `8080`.
- `CLI_PORT`: telnet CLI port. Default: `5959`.
- `PUBLISH_INTERFACE`: host interface for published ports. Default: `0.0.0.0`.
- `QUERY_DEFAULT_LIMIT`: default search result limit. Default: `50`.
- `QUERY_MAX_LIMIT`: maximum search result limit. Default: `500`.
- `API_RATE_LIMIT_PER_MINUTE`: simple per-client API rate limit. Set `0` to disable.
- `LOG_LEVEL`: Python logging level. Default: `INFO`.

## Source Configuration

DX cluster sources live in [config/sources.yaml](/opt/dx-spot-collector/config/sources.yaml).

Example:

```yaml
default_username: ZB2TT
sources:
  - name: dxc-hamserve
    host: dxc.hamserve.uk
    port: 7300
    enabled: true
```

Fields:

- `name`: unique source identifier stored with spots.
- `host`: telnet hostname.
- `port`: telnet port.
- `username`: optional callsign override for that source.
- `enabled`: set `false` to keep a source in config without connecting to it.
- `init_commands`: optional list of commands sent after login.

Public clusters are operated by third parties. Disable unreliable sources or replace defaults with preferred local/regional nodes.

## Deduplication Settings

The dedupe hash includes normalized spotter, spotted callsign, rounded frequency, time bucket, and mode. Increase `DEDUPE_WINDOW_SECONDS` if duplicate spots from different clusters arrive farther apart. Decrease it if independent repeated spots are being merged too aggressively.

## Binding Safely

For local-only access:

```bash
sudo ./scripts/deploy.sh --interface 127.0.0.1
```

For LAN/public access:

```bash
sudo ./scripts/deploy.sh --interface 0.0.0.0
```

If exposed outside a trusted network, put the API behind a reverse proxy with authentication and TLS.

