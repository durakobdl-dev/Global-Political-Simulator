"""Integration test: autosave round-trip via WorldSnapshot.

Each tick saves a snapshot row; ``from_session(load_latest=True)`` must
restore the world from the newest one (day index and economy state).
"""
import uuid
from datetime import date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.db import Base
import app.models  # noqa: F401  (register every table on Base.metadata)
from app.models.country import Country
from app.simulation.world.game_world import GameWorld


def _new_session(db_session):
    """A second session bound to the same shared-cache database."""
    url = db_session.get_bind().url  # sqlite shared-cache in-memory
    engine = create_engine(str(url), poolclass=StaticPool)
    return sessionmaker(bind=engine)()


def test_autosave_roundtrip(db_session):
    c = Country(id="US", name="United States", gdp_usd=2e12,
                population=260_000_000, approval=50.0,
                gov_budget_usd=4e11, public_debt_usd=1.6e12)
    db_session.add(c)
    db_session.commit()

    world = GameWorld.from_session(db_session, start_date=date(1991, 1, 1))
    for _ in range(5):
        world.run_tick()

    restored = GameWorld.from_session(_new_session(db_session),
                                      load_latest=True)
    assert restored.time.day_index == 5
    assert restored.get("US").gdp_usd == world.get("US").gdp_usd
