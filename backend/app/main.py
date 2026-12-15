"""FastAPI application factory."""

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.database.db import Base, engine
from app.scheduler.jobs import start_scheduler, shutdown_scheduler
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables that already have models defined; rest land via Alembic.
    Base.metadata.create_all(bind=engine)
    start_scheduler(settings.SECONDS_PER_GAME_DAY)
    yield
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
    return {"status": "ok"}
