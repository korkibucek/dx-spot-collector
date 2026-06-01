# Operations

## Logs

```bash
sudo ./scripts/deploy.sh --logs
docker compose logs -f collector
docker compose logs -f search
docker compose logs -f db
```

Application logs are JSON-formatted. Useful fields include `source`, `spotter`, `spotted`, `frequency_khz`, and `dedupe_hash`.

## Status

```bash
sudo ./scripts/deploy.sh --status
docker compose ps
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8081/health
```

## Restart

```bash
docker compose restart collector
docker compose restart search
docker compose restart
```

## Backup

Create a compressed PostgreSQL backup:

```bash
docker compose exec -T db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > dxspots.sql.gz
```

If your shell has not loaded `.env`, source it first:

```bash
set -a
. ./.env
set +a
```

## Restore

Restore into a running database:

```bash
gunzip -c dxspots.sql.gz | docker compose exec -T db psql -U "$POSTGRES_USER" "$POSTGRES_DB"
```

For a destructive full restore, stop the stack, purge data, redeploy, then restore.

## Source Reliability

If a cluster repeatedly fails:

1. Check `docker compose logs collector`.
2. Confirm the host and port still accept telnet.
3. Set `enabled: false` in `config/sources.yaml` or replace the source.
4. Restart the collector.

## Troubleshooting

API unhealthy:

- Check `docker compose ps`.
- Check database logs.
- Confirm `.env` database credentials match the database container.

No spots arriving:

- Check collector logs for connection failures.
- Confirm outbound telnet is allowed from the host/network.
- Try fewer sources to isolate unreliable endpoints.
- Connect manually with `telnet <host> <port>` from the host.

CLI connects but searches are empty:

- Check `/stats`.
- Wait for public clusters to emit spots.
- Confirm collector health at port `8081`.

## Security Notes

- Do not expose the API publicly without reverse-proxy authentication and TLS.
- Keep `.env` permissions restrictive.
- PostgreSQL is intentionally not published to the host.
- Rotate `POSTGRES_PASSWORD` for production use if `.env.example` defaults were used manually.

