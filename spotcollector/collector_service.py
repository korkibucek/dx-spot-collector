from __future__ import annotations

import asyncio
import logging
import signal
from typing import Any

import uvicorn
from fastapi import FastAPI

from .collector import CollectorService
from .config import load_settings, load_sources
from .db import Database
from .logging import configure_logging


LOGGER = logging.getLogger(__name__)


def create_health_app(service: CollectorService, db: Database) -> FastAPI:
    app = FastAPI(title="DX Spot Collector Health", version="0.1.0")

    @app.get("/health")
    async def health() -> dict[str, Any]:
        db_healthy = await db.health()
        payload = service.health()
        payload["database"] = db_healthy
        payload["status"] = "ok" if db_healthy and payload["configured_sources"] > 0 else "unhealthy"
        return payload

    return app


async def main_async() -> None:
    settings = load_settings()
    configure_logging(settings.log_level)
    sources = load_sources(settings.sources_file, default_username=settings.collector_callsign)

    db = Database(settings.database_url)
    await db.connect()
    service = CollectorService(settings, sources, db)
    await service.start()

    app = create_health_app(service, db)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=settings.collector_health_host,
            port=settings.collector_health_port,
            log_config=None,
            access_log=False,
        )
    )

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    server_task = asyncio.create_task(server.serve(), name="collector-health")
    try:
        await stop_event.wait()
    finally:
        LOGGER.info("collector service shutting down")
        server.should_exit = True
        await service.stop()
        await db.close()
        await server_task


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

