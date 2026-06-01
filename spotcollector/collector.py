from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .config import Settings, SourceConfig
from .db import Database
from .dedupe import build_dedupe_hash
from .domain import utc_now
from .parser import SpotParseError, parse_dx_spot


LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SourceState:
    name: str
    host: str
    port: int
    connected: bool = False
    last_connected_at: datetime | None = None
    last_received_at: datetime | None = None
    last_error: str | None = None
    reconnect_attempts: int = 0
    parsed_spots: int = 0
    parse_failures: int = 0


class ClusterClient:
    def __init__(
        self,
        source: SourceConfig,
        settings: Settings,
        db: Database,
        state: SourceState,
    ) -> None:
        self.source = source
        self.settings = settings
        self.db = db
        self.state = state

    async def run(self, stop_event: asyncio.Event) -> None:
        backoff_seconds = 1.0
        while not stop_event.is_set():
            try:
                await self._connect_and_read(stop_event)
                backoff_seconds = 1.0
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.state.connected = False
                self.state.last_error = str(exc)
                self.state.reconnect_attempts += 1
                LOGGER.warning(
                    "DX cluster connection failed",
                    extra={
                        "source": self.source.name,
                        "host": self.source.host,
                        "port": self.source.port,
                        "error": str(exc),
                        "backoff_seconds": backoff_seconds,
                    },
                )
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=backoff_seconds)
                except asyncio.TimeoutError:
                    pass
                backoff_seconds = min(backoff_seconds * 2, 300)

    async def _connect_and_read(self, stop_event: asyncio.Event) -> None:
        reader, writer = await asyncio.open_connection(self.source.host, self.source.port)
        self.state.connected = True
        self.state.last_connected_at = utc_now()
        self.state.last_error = None
        LOGGER.info(
            "connected to DX cluster",
            extra={"source": self.source.name, "host": self.source.host, "port": self.source.port},
        )
        try:
            await self._login(writer)
            last_keepalive = time.monotonic()
            while not stop_event.is_set():
                try:
                    data = await asyncio.wait_for(reader.readline(), timeout=60)
                except asyncio.TimeoutError:
                    if time.monotonic() - last_keepalive >= 60:
                        writer.write(b"\n")
                        await writer.drain()
                        last_keepalive = time.monotonic()
                    continue

                if not data:
                    raise ConnectionError("cluster closed connection")

                line = data.decode("utf-8", errors="ignore").strip()
                if not line:
                    continue
                self.state.last_received_at = utc_now()
                await self._handle_line(line)
        finally:
            self.state.connected = False
            writer.close()
            try:
                await writer.wait_closed()
            except ConnectionError:
                pass

    async def _login(self, writer: asyncio.StreamWriter) -> None:
        writer.write((self.source.username + "\n").encode("utf-8"))
        await writer.drain()
        for command in self.source.init_commands:
            await asyncio.sleep(0.2)
            writer.write((command + "\n").encode("utf-8"))
            await writer.drain()

    async def _handle_line(self, line: str) -> None:
        if "DX de" not in line and "dx de" not in line.lower():
            return

        received_at = datetime.now(timezone.utc)
        try:
            spot = parse_dx_spot(line, source_cluster=self.source.name, received_at=received_at)
            spot.dedupe_hash = build_dedupe_hash(
                spot,
                window_seconds=self.settings.dedupe_window_seconds,
                frequency_round_khz=self.settings.dedupe_frequency_round_khz,
            )
            await self.db.record_spot(spot)
            self.state.parsed_spots += 1
            LOGGER.info(
                "recorded DX spot",
                extra={
                    "source": self.source.name,
                    "spotter": spot.spotter_callsign,
                    "spotted": spot.spotted_callsign,
                    "frequency_khz": spot.frequency_khz,
                    "dedupe_hash": spot.dedupe_hash,
                },
            )
        except SpotParseError as exc:
            self.state.parse_failures += 1
            await self.db.record_parse_failure(self.source.name, line, str(exc), received_at)
            LOGGER.info(
                "failed to parse DX spot",
                extra={"source": self.source.name, "reason": str(exc), "raw_line": line},
            )


class CollectorService:
    def __init__(self, settings: Settings, sources: list[SourceConfig], db: Database) -> None:
        self.settings = settings
        self.sources = [source for source in sources if source.enabled]
        self.db = db
        self.stop_event = asyncio.Event()
        self.states: dict[str, SourceState] = {
            source.name: SourceState(name=source.name, host=source.host, port=source.port)
            for source in self.sources
        }
        self.tasks: list[asyncio.Task[None]] = []

    async def start(self) -> None:
        for source in self.sources:
            client = ClusterClient(source, self.settings, self.db, self.states[source.name])
            self.tasks.append(asyncio.create_task(client.run(self.stop_event), name=source.name))
        LOGGER.info("collector started", extra={"source_count": len(self.sources)})

    async def stop(self) -> None:
        self.stop_event.set()
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        LOGGER.info("collector stopped")

    def health(self) -> dict[str, Any]:
        connected = sum(1 for state in self.states.values() if state.connected)
        return {
            "status": "ok" if connected > 0 else "starting",
            "configured_sources": len(self.sources),
            "connected_sources": connected,
            "sources": {
                name: {
                    "host": state.host,
                    "port": state.port,
                    "connected": state.connected,
                    "last_connected_at": state.last_connected_at,
                    "last_received_at": state.last_received_at,
                    "last_error": state.last_error,
                    "reconnect_attempts": state.reconnect_attempts,
                    "parsed_spots": state.parsed_spots,
                    "parse_failures": state.parse_failures,
                }
                for name, state in self.states.items()
            },
        }

