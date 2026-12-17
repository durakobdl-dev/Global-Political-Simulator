"""S1: deterministic MilitaryPower seeding in the tick pre-load.

Countries start the sim with no military rows; the tick creates them
lazily from GDP (budget = 5% of GDP, personnel = GDP/250k) and refreshes
budget + tech_index once per game year (day % 365).
"""
from datetime import date

from app.models.country import Country
from app.models.military import MilitaryPower
from app.simulation.world.game_world import GameWorld


def _world_two(db_session):
    for cid, gdp in (("AL", 2e12), ("BL", 1e12)):
        c = Country(id=cid, name=cid, gdp_usd=gdp, population=10_000_000,
                    gov_budget_usd=0.2 * gdp)
        db_session.add(c)
    db_session.commit()
    return GameWorld.from_session(db_session, start_date=date(1991, 1, 1))


def test_baseline_power_seeding_on_first_tick(db_session):
    world = _world_two(db_session)
    assert db_session.query(MilitaryPower).count() == 0
    world.run_tick()
    al = db_session.get(MilitaryPower, "AL")
    assert al is not None, "first tick should create MilitaryPower rows"
    assert al.budget_usd == 0.05 * 2e12
    assert al.personnel == 2e12 / 250_000.0
    assert al.tech_index == 0.0  # no tech domains yet


def test_personnel_not_refreshed_yearly(db_session):
    world = _world_two(db_session)
    world.run_tick()  # day 1: rows created at seed GDP
    world.time.advance_days(363)   # -> day 364; the next run_tick lands on 365
    c = db_session.get(Country, "AL")
    c.gdp_usd = 4e12
    db_session.commit()
    world.run_tick()  # day 365: yearly refresh
    al = db_session.get(MilitaryPower, "AL")
    assert al.personnel == 2e12 / 250_000.0, "personnel is seed-only"


def test_yearly_budget_refresh_tracks_gdp(db_session):
    world = _world_two(db_session)
    world.run_tick()  # day 1: created at seed GDP (2e12)
    world.time.advance_days(363)  # -> day 364; the next run_tick lands on 365
    c = db_session.get(Country, "AL")
    c.gdp_usd = 4e12
    db_session.commit()
    world.run_tick()  # day 365
    al = db_session.get(MilitaryPower, "AL")
    assert al.budget_usd == 0.05 * 4e12


def test_power_seeding_deterministic(db_session):
    world = _world_two(db_session)
    for _ in range(3):
        world.run_tick()
    got = {p.id: (p.budget_usd, p.personnel, p.tech_index)
           for p in db_session.query(MilitaryPower).all()}
    assert got["AL"] == (0.05 * 2e12, 2e12 / 250_000.0, 0.0)
    assert got["BL"] == (0.05 * 1e12, 1e12 / 250_000.0, 0.0)
