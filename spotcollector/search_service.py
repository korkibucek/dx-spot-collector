from __future__ import annotations

import asyncio
import logging
import signal

import uvicorn

from .api import create_app
from .cli import TelnetCliServer
from .config import load_settings
from .db import Database
from .logging import configure_logging


LOGGER = logging.getLogger(__name__)


async def main_async() -> None:
    settings = load_settings()
    configure_logging(settings.log_level)

    db = Database(settings.database_url)
    await db.connect()

    app = create_app(settings=settings, db=db, manage_db=False)
    api_server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=settings.api_host,
            port=settings.api_port,
            log_config=None,
            access_log=False,
        )
    )
    cli_server = TelnetCliServer(
        db=db,
        default_limit=settings.query_default_limit,
        max_limit=settings.query_max_limit,
    )
    await cli_server.start(settings.cli_host, settings.cli_port)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    api_task = asyncio.create_task(api_server.serve(), name="api")
    LOGGER.info(
        "search service started",
        extra={
            "api_host": settings.api_host,
            "api_port": settings.api_port,
            "cli_host": settings.cli_host,
            "cli_port": settings.cli_port,
        },
    )
    try:
        await stop_event.wait()
    finally:
        LOGGER.info("search service shutting down")
        api_server.should_exit = True
        await cli_server.close()
        await db.close()
        await api_task


def main() -> None:
    asyncio.run(main_async())


if __name__ == "__main__":
    main()

