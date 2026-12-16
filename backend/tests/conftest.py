"""Shared fixtures — in-memory SQLite per test."""
from datetime import date
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401  (register every table on Base.metadata)
from app.database.db import Base
from app.simulation.world.game_world import GameWorld


@pytest.fixture
def db_session():
    # Shared-cache in-memory DB with a per-test unique name: the pool
    # (and any TestClient thread) opens several connections; :memory:
    # would give each its own empty database, so the shared cache keeps
    # them all on the same one, and the uuid isolates tests from each
    # other.
    import uuid
    from sqlalchemy.pool import StaticPool

    name = f"gpstest-{uuid.uuid4().hex}"
    engine = create_engine(
        f"sqlite:///file:{name}?mode=memory&cache=shared&uri=True",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # one connection, reused by every session
    )
    Base.metadata.create_all(bind=engine)
    # Match production SessionLocal (app/database/db.py): after the tick's
    # commit() the 190 Country rows stay loaded instead of expiring, so the
    # next tick's batch load doesn't re-fetch everything (perf gate).
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    yield session
    session.close()


@pytest.fixture
def world(db_session):
    return GameWorld.from_session(db_session, start_date=date(1991, 1, 1))


@pytest.fixture
def service(world):
    from app.services.news.service import NewsService
    return NewsService(world.session, world.bus)


@pytest.fixture
def client(db_session):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database.db import get_db

    def _override():
        yield db_session

    app.dependency_overrides[get_db] = _override
    yield TestClient(app)
    app.dependency_overrides.clear()
