from __future__ import annotations

import asyncio
import logging
import shlex
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .db import Database, SpotFilters
from .timeparse import parse_time_value


LOGGER = logging.getLogger(__name__)
BANNER = "ZB2TT Spot Collector CLI\r\nType HELP for commands.\r\n\r\n"
PROMPT = "spotdb> "


@dataclass(slots=True)
class CliCommand:
    action: str
    filters: SpotFilters = field(default_factory=SpotFilters)
    limit: int | None = None
    offset: int = 0
    message: str | None = None


def parse_cli_command(line: str, default_limit: int = 50) -> CliCommand:
    try:
        tokens = shlex.split(line)
    except ValueError as exc:
        return CliCommand(action="error", message=str(exc))
    if not tokens:
        return CliCommand(action="noop")

    command = tokens[0].upper()
    args = tokens[1:]

    try:
        if command in {"QUIT", "EXIT", "BYE"}:
            return CliCommand(action="quit")
        if command in {"HELP", "?"}:
            return CliCommand(action="help")
        if command == "STATS":
            return CliCommand(action="stats")
        if command == "SOURCES":
            return CliCommand(action="sources")
        if command == "RECENT":
            return CliCommand(action="query", limit=parse_optional_limit(args, default_limit))
        if command == "FIND":
            return parse_find(args, default_limit)
        if command == "BAND":
            require_args(args, 1, "BAND requires a band, for example BAND 20M")
            return CliCommand(
                action="query", filters=SpotFilters(band=args[0]), limit=default_limit
            )
        if command == "MODE":
            require_args(args, 1, "MODE requires a mode, for example MODE CW")
            return CliCommand(
                action="query", filters=SpotFilters(mode=args[0]), limit=default_limit
            )
        if command == "FREQ":
            require_args(args, 2, "FREQ requires min and max kHz, for example FREQ 14000 14350")
            return CliCommand(
                action="query",
                filters=SpotFilters(min_frequency=float(args[0]), max_frequency=float(args[1])),
                limit=default_limit,
            )
        if command == "SOURCE":
            require_args(args, 1, "SOURCE requires a cluster name")
            return CliCommand(
                action="query", filters=SpotFilters(source=args[0]), limit=default_limit
            )
        if command == "SINCE":
            require_args(args, 1, "SINCE requires a duration or timestamp, for example SINCE 1h")
            return CliCommand(
                action="query",
                filters=SpotFilters(since=parse_time_value(args[0])),
                limit=default_limit,
            )
    except ValueError as exc:
        return CliCommand(action="error", message=str(exc))

    return CliCommand(action="error", message=f"unknown command: {command}")


def parse_find(args: list[str], default_limit: int) -> CliCommand:
    require_args(args, 1, "FIND requires a callsign")
    subcommand = args[0].upper()
    if subcommand == "CALL":
        require_args(args, 2, "FIND CALL requires a callsign")
        return CliCommand(
            action="query", filters=SpotFilters(callsign=args[1]), limit=default_limit
        )
    if subcommand == "SPOTTER":
        require_args(args, 2, "FIND SPOTTER requires a spotter callsign")
        return CliCommand(
            action="query", filters=SpotFilters(spotter=args[1]), limit=default_limit
        )
    return CliCommand(action="query", filters=SpotFilters(callsign=args[0]), limit=default_limit)


def parse_optional_limit(args: list[str], default_limit: int) -> int:
    if not args:
        return default_limit
    try:
        return max(1, int(args[0]))
    except ValueError as exc:
        raise ValueError("limit must be a number") from exc


def require_args(args: list[str], count: int, message: str) -> None:
    if len(args) < count:
        raise ValueError(message)


def help_text() -> str:
    return (
        "Commands:\r\n"
        "  HELP\r\n"
        "  RECENT [limit]\r\n"
        "  FIND <callsign>\r\n"
        "  FIND CALL <callsign>\r\n"
        "  FIND SPOTTER <callsign>\r\n"
        "  BAND <band>\r\n"
        "  MODE <mode>\r\n"
        "  FREQ <min_khz> <max_khz>\r\n"
        "  SOURCE <cluster_name>\r\n"
        "  SINCE <1h|24h|ISO-8601>\r\n"
        "  STATS\r\n"
        "  SOURCES\r\n"
        "  QUIT\r\n"
    )


def format_spots(spots: list[dict[str, Any]]) -> str:
    if not spots:
        return "No spots found.\r\n"

    lines = [
        "Time UTC              Freq      Band   Mode   Spotter     DX          Comment",
        "-------------------   --------  -----  -----  ----------  ----------  ------------------------------",
    ]
    for spot in spots:
        timestamp = spot.get("spotted_at") or spot.get("received_at")
        lines.append(
            f"{format_time(timestamp):<19}   "
            f"{float(spot['frequency_khz']):>8.1f}  "
            f"{(spot.get('band') or '-'):>5}  "
            f"{(spot.get('mode') or '-'):>5}  "
            f"{spot['spotter_callsign']:<10.10}  "
            f"{spot['spotted_callsign']:<10.10}  "
            f"{truncate(spot.get('comment') or '', 30)}"
        )
    lines.append(f"{len(spots)} result{'s' if len(spots) != 1 else ''}.")
    return "\r\n".join(lines) + "\r\n"


def format_time(value: datetime | str | None) -> str:
    if value is None:
        return "-"
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        parsed = value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def truncate(value: str, max_length: int) -> str:
    if len(value) <= max_length:
        return value
    return value[: max_length - 1] + "."


def format_stats(stats: dict[str, Any]) -> str:
    lines = [
        f"Total spots: {stats.get('total_spots', 0)}",
        f"Last hour:   {stats.get('spots_last_hour', 0)}",
        f"Last 24h:    {stats.get('spots_last_24h', 0)}",
        f"Newest:      {format_time(stats.get('newest_received_at'))}",
        "",
        "Top sources:",
    ]
    for source in stats.get("sources", [])[:10]:
        lines.append(
            f"  {source['source_cluster']:<24} {source['sightings']:>8} "
            f"last {format_time(source.get('last_seen_at'))}"
        )
    return "\r\n".join(lines) + "\r\n"


def format_sources(sources: list[dict[str, Any]]) -> str:
    if not sources:
        return "No source sightings recorded yet.\r\n"
    lines = ["Source                    Sightings  Last seen UTC"]
    for source in sources:
        lines.append(
            f"{source['source_cluster']:<25} {source['sightings']:>8}  "
            f"{format_time(source.get('last_seen_at'))}"
        )
    return "\r\n".join(lines) + "\r\n"


class TelnetCliServer:
    def __init__(self, db: Database, default_limit: int, max_limit: int) -> None:
        self.db = db
        self.default_limit = default_limit
        self.max_limit = max_limit
        self.server: asyncio.Server | None = None

    async def start(self, host: str, port: int) -> None:
        self.server = await asyncio.start_server(self.handle_client, host=host, port=port)
        LOGGER.info("telnet CLI listening", extra={"host": host, "port": port})

    async def close(self) -> None:
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        peer = writer.get_extra_info("peername")
        LOGGER.info("CLI client connected", extra={"peer": peer})
        try:
            await write_line(writer, BANNER + PROMPT, already_has_newline=True)
            while not reader.at_eof():
                data = await reader.readline()
                if not data:
                    break
                line = data.decode("utf-8", errors="ignore").strip()
                response, should_quit = await self.execute(line)
                if response:
                    await write_line(writer, response, already_has_newline=True)
                if should_quit:
                    break
                await write_line(writer, PROMPT, already_has_newline=True)
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            await writer.wait_closed()
            LOGGER.info("CLI client disconnected", extra={"peer": peer})

    async def execute(self, line: str) -> tuple[str, bool]:
        command = parse_cli_command(line, default_limit=self.default_limit)
        if command.action == "noop":
            return "", False
        if command.action == "quit":
            return "Bye.\r\n", True
        if command.action == "help":
            return help_text(), False
        if command.action == "error":
            return f"Error: {command.message}\r\nType HELP for commands.\r\n", False
        if command.action == "stats":
            return format_stats(await self.db.stats()), False
        if command.action == "sources":
            return format_sources(await self.db.list_sources()), False
        if command.action == "query":
            limit = max(1, min(command.limit or self.default_limit, self.max_limit))
            spots = await self.db.search_spots(command.filters, limit=limit, offset=command.offset)
            return format_spots(spots), False
        return "Internal error.\r\n", False


async def write_line(
    writer: asyncio.StreamWriter, value: str, already_has_newline: bool = False
) -> None:
    if not already_has_newline and not value.endswith("\r\n"):
        value += "\r\n"
    writer.write(value.encode("utf-8"))
    await writer.drain()

