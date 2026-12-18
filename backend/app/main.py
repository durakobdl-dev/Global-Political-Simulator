"""FastAPI application factory (single process: web + scheduler + bot polling)."""

import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.database.db import Base, engine
from app.scheduler.jobs import start_scheduler, shutdown_scheduler
from app.core.config import settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables that already have models defined; rest land via Alembic.
    Base.metadata.create_all(bind=engine)
    start_scheduler(settings.SECONDS_PER_GAME_DAY)
    # Bot polling in the SAME process (Render free plan: a separate worker
    # would go idle-sleep and stop receiving updates).
    from app.bot import start_bot, stop_bot

    bot_task = start_bot(app)
    yield
    if bot_task is not None:
        await stop_bot()
    shutdown_scheduler()


app = FastAPI(title="Global Political Simulator", lifespan=lifespan)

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
