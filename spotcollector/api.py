from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse

from .config import Settings, load_settings
from .db import Database, SpotFilters
from .timeparse import parse_time_value


def create_app(
    settings: Settings | None = None,
    db: Database | None = None,
    manage_db: bool = True,
) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if app.state.manage_db:
            await app.state.db.connect()
        try:
            yield
        finally:
            if app.state.manage_db:
                await app.state.db.close()

    app = FastAPI(
        title="DX Spot Collector API",
        version="0.1.0",
        description="Search API for collected Ham Radio DX cluster spots.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.db = db or Database(settings.database_url)
    app.state.manage_db = manage_db
    app.state.rate_windows = defaultdict(deque)

    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        limit = app.state.settings.api_rate_limit_per_minute
        if limit <= 0 or request.url.path == "/health":
            return await call_next(request)

        client = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window = app.state.rate_windows[client]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "rate limit exceeded"},
                headers={"Retry-After": "60"},
            )
        window.append(now)
        return await call_next(request)

    @app.get("/health")
    async def health() -> dict[str, Any]:
        healthy = await app.state.db.health()
        return {"status": "ok" if healthy else "unhealthy", "database": healthy}

    @app.get("/spots/recent")
    async def recent_spots(
        limit: Annotated[int, Query(ge=1)] = settings.query_default_limit,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[dict[str, Any]]:
        return await app.state.db.recent_spots(clamp_limit(limit, settings), offset=offset)

    @app.get("/spots/search")
    async def search_spots(
        callsign: str | None = None,
        spotter: str | None = None,
        band: str | None = None,
        mode: str | None = None,
        source: str | None = None,
        since: str | None = None,
        until: str | None = None,
        min_frequency: float | None = None,
        max_frequency: float | None = None,
        limit: Annotated[int, Query(ge=1)] = settings.query_default_limit,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[dict[str, Any]]:
        try:
            filters = SpotFilters(
                callsign=callsign,
                spotter=spotter,
                band=band,
                mode=mode,
                source=source,
                since=parse_time_value(since),
                until=parse_time_value(until),
                min_frequency=min_frequency,
                max_frequency=max_frequency,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return await app.state.db.search_spots(
            filters, limit=clamp_limit(limit, settings), offset=offset
        )

    @app.get("/spots/callsign/{callsign}")
    async def spots_by_callsign(
        callsign: Annotated[str, Path(min_length=1)],
        limit: Annotated[int, Query(ge=1)] = settings.query_default_limit,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[dict[str, Any]]:
        return await app.state.db.search_spots(
            SpotFilters(callsign=callsign), limit=clamp_limit(limit, settings), offset=offset
        )

    @app.get("/spots/spotter/{callsign}")
    async def spots_by_spotter(
        callsign: Annotated[str, Path(min_length=1)],
        limit: Annotated[int, Query(ge=1)] = settings.query_default_limit,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[dict[str, Any]]:
        return await app.state.db.search_spots(
            SpotFilters(spotter=callsign), limit=clamp_limit(limit, settings), offset=offset
        )

    @app.get("/spots/band/{band}")
    async def spots_by_band(
        band: Annotated[str, Path(min_length=1)],
        limit: Annotated[int, Query(ge=1)] = settings.query_default_limit,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[dict[str, Any]]:
        return await app.state.db.search_spots(
            SpotFilters(band=band), limit=clamp_limit(limit, settings), offset=offset
        )

    @app.get("/spots/frequency")
    async def spots_by_frequency(
        min: Annotated[float, Query(alias="min")],
        max: Annotated[float, Query(alias="max")],
        limit: Annotated[int, Query(ge=1)] = settings.query_default_limit,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> list[dict[str, Any]]:
        if min > max:
            raise HTTPException(status_code=400, detail="min must be <= max")
        return await app.state.db.search_spots(
            SpotFilters(min_frequency=min, max_frequency=max),
            limit=clamp_limit(limit, settings),
            offset=offset,
        )

    @app.get("/stats")
    async def stats() -> dict[str, Any]:
        return await app.state.db.stats()

    return app


def clamp_limit(limit: int, settings: Settings) -> int:
    return max(1, min(limit, settings.query_max_limit))


def json_safe_datetime(value: datetime | None) -> str | None:
    return value.isoformat() if value else None
