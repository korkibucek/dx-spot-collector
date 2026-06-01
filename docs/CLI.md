# Telnet CLI

The telnet CLI runs from the `search` container. Default port: `5959`.

Connect:

```bash
telnet <host> 5959
```

Banner:

```text
ZB2TT Spot Collector CLI
Type HELP for commands.

spotdb>
```

## Commands

```text
HELP
RECENT
RECENT 50
FIND ZB2TT
FIND CALL ZB2TT
FIND SPOTTER EA7XYZ
BAND 20M
MODE CW
FREQ 14000 14350
SOURCE dxc-hamserve
SINCE 1h
SINCE 24h
STATS
SOURCES
QUIT
EXIT
```

## Notes

- Commands are line-oriented.
- Unknown commands return an error and keep the session open.
- Multiple users can connect at the same time.
- Results are limited by `QUERY_DEFAULT_LIMIT` and `QUERY_MAX_LIMIT`.
- Timestamps are UTC.

