"""Integration test: 365 game days for 20 countries, bounds check."""
from datetime import date

import pytest

from app.models.country import Country
from app.services.economy.gdp import Sector
from app.services.regions.engine import allocate_regions
from app.simulation.world.game_world import GameWorld


@pytest.fixture
def twenty_countries(db_session):
    countries = []
    for i in range(20):
        code = f"C{i:02d}"
        gdp = 1e11 * (i + 1)
        c = Country(
            id=code, name=f"Country {i}",
            gdp_usd=gdp,
            population=10_000_000 * (i + 1),
            gov_budget_usd=2e10 * (i + 1),
            public_debt_usd=5e10 * (i + 1),
            inflation_pct=5.0,
            unemployment_pct=6.0,
            tax_rate_pct=25.0,
            rd_share=0.02,
        )
        c.sectors = {
            "industry": Sector(output_base=gdp * 0.4, productivity=1.0),
            "services": Sector(output_base=gdp * 0.6, productivity=1.0),
        }
        db_session.add(c)
        countries.append(c)
    db_session.commit()
    for c in countries:
        allocate_regions(c, db_session)
    db_session.commit()
    return countries


def test_365_days_bounds(db_session, twenty_countries):
    world = GameWorld.from_session(db_session, start_date=date(1991, 1, 1))
    initial_gdps = {c.id: c.gdp_usd for c in twenty_countries}
    for _ in range(365):
        world.time.advance_days(1)
        world.run_economy_tick()
    for c in twenty_countries:
        db_session.refresh(c)
        assert c.gdp_usd > 0, f"{c.id} gdp non-positive"
        assert c.gdp_usd < initial_gdps[c.id] * 100, f"{c.id} gdp exploded"
        assert -10 <= c.inflation_pct <= 100, f"{c.id} inflation out of range"
        assert c.public_debt_usd < 5 * c.gdp_usd, f"{c.id} debt unbounded"
