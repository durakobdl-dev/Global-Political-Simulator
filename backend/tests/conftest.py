"""Shared fixtures — in-memory SQLite per test."""
from datetime import date
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.db import Base
from app.simulation.world.game_world import GameWorld


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()


@pytest.fixture
def world(db_session):
    return GameWorld.from_session(db_session, start_date=date(1991, 1, 1))
