"""FastAPI application factory (single process: web + scheduler + bot polling).

Run (Render startCommand): ``python -m app.main`` — serves uvicorn on
0.0.0.0:$PORT (Render injects PORT), starts the APScheduler and embeds
the Telegram bot polling in the same event loop.
"""

import asyncio
import logging
import os
import traceback
from typing import Any

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.database.db import Base, engine
from app.scheduler.jobs import start_scheduler, shutdown_scheduler
from app.core.config import settings

logger = logging.getLogger(__name__)


def _env_present(name: str) -> str:
    """Report whether an env var is set (presence only, never values)."""
    return "set" if os.environ.get(name) else "unset"


def _log_env_safety() -> None:
    """Log which env vars are present — presence only, never values."""
    logger.info(
        "[boot] env: BOT_TOKEN=%s TELEGRAM_BOT_TOKEN=%s ADMIN_API_KEY=%s "
        "ADMIN_USERNAMES=%s DATABASE_URL=%s",
        _env_present("BOT_TOKEN"),
        _env_present("TELEGRAM_BOT_TOKEN"),
        _env_present("ADMIN_API_KEY"),
        _env_present("ADMIN_USERNAMES"),
        _env_present("DATABASE_URL"),
    )


def _install_task_death_logging() -> None:
    """Log any background task death with the FULL traceback.

    aiogram polling, APScheduler jobs and anything else scheduled via
    asyncio.create_task must never fail silently — Render's
    "Application exited early" needs a traceback in the logs.
    """
    import asyncio as _aio

    orig_create_task = _aio.create_task

    def _logged_create_task(coro, **kwargs: Any) -> _aio.Task:
        task = orig_create_task(coro, **kwargs)

        def _done(t: _aio.Task) -> None:
            if t.cancelled():
                return
            exc = t.exception()
            if exc is None:
                return
            logger.error(
                "[bg] background task died:\n%s",
                "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            )

        task.add_done_callback(_done)
        return task

    _aio.create_task = _logged_create_task
    logger.debug("[boot] installed asyncio task-death logging")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables that already have models defined; rest land via Alembic.
    Base.metadata.create_all(bind=engine)

    # Seed initial countries data if DB is empty (first deploy on Neon/Render)
    from app.database.db import SessionLocal
    from app.models.country import Country
    from scripts.load_seed import load_seed
    import json
    from pathlib import Path

    session = SessionLocal()
    try:
        country_count = session.query(Country).count()
        if country_count == 0:
            logger.info("[boot] DB empty — loading seed data (190 countries)...")
            seed_path = Path(__file__).resolve().parents[1] / "data" / "historical" / "countries_1991.json"
            with open(seed_path, encoding="utf-8") as fh:
                seed = json.load(fh)
            n = load_seed(session, seed)
            logger.info("[boot] seeded %d countries", n)
        else:
            logger.info("[boot] DB already has %d countries — skipping seed", country_count)
    finally:
        session.close()

    start_scheduler(settings.SECONDS_PER_GAME_DAY)
    # Bot polling in the SAME process (Render free plan: a separate worker
    # would go idle-sleep and stop receiving updates).
    from app.bot import start_bot, stop_bot

    bot_task = start_bot(app)
    _log_env_safety()
    logger.info("[app started] web + scheduler + bot polling in one process")
    try:
        yield
    finally:
        if bot_task is not None:
            await stop_bot()
        shutdown_scheduler()


app = FastAPI(title="Global Political Simulator", lifespan=lifespan)

# CORS — restrict to the frontend origin (Render injects GPS_WEB_URL)
from fastapi.middleware.cors import CORSMiddleware

allowed_origins = os.environ.get("GPS_WEB_URL", "").split(",")
# Filter out empty strings and http:// (only allow https://)
allowed_origins = [o.strip() for o in allowed_origins if o.strip() and o.strip().startswith("https://")]

# Fallback for development if GPS_WEB_URL not set
if not allowed_origins:
    allowed_origins = ["https://mir-xhl6.onrender.com"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Admin-Key", "Authorization"],
)

from app.api.v1.endpoints import news as news_endpoints  # noqa: E402
from app.api.v1.endpoints import admin as admin_endpoints  # noqa: E402
from app.api.v1.endpoints import countries as country_endpoints  # noqa: E402

app.include_router(news_endpoints.router)
app.include_router(admin_endpoints.router)
app.include_router(country_endpoints.router)


@app.get("/health")
def health():
    """Readiness probe: the DB must be reachable for the process to serve."""
    from fastapi.responses import JSONResponse
    from sqlalchemy import text

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as e:  # pragma: no cover — surfaces as 503 on Render
        return JSONResponse(status_code=503,
                            content={"status": "db-error", "detail": str(e)})
    return {"status": "ok"}


def main() -> None:
    """Entry point: ``python -m app.main``.

    Reads PORT from settings (which reads from environment — Render injects
    its own PORT; locally defaults to 8000), binds 0.0.0.0 (Render's
    proxy forwards to the container IP), and runs uvicorn — which keeps
    the process alive for the web server, scheduler and bot polling.
    Nothing exits early.
    """
    import uvicorn

    host = os.environ.get("HOST", "0.0.0.0")
    port = settings.PORT
    _install_task_death_logging()
    logger.info("[boot] starting uvicorn on %s:%d (web+scheduler+bot)", host, port)
    # uvicorn.run blocks until the server stops — this is what keeps the
    # Render process alive.
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
