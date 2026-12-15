"""Integration test: full engine chain over 30 game days.

``run_tick`` must run the whole chain (economy → energy → infrastructure
→ ecology → politics → diplomacy+AI → military → news) so that a world
with no external input stays bounded for every country.
"""
import math
from datetime import date

import pytest

from app.models.country import Country
from app.services.economy.gdp import Sector
from app.simulation.world.game_world import GameWorld


@pytest.fixture
def seeded_world(db_session):
    countries = []
    for i in range(10):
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
            approval=50.0,
            rd_share=0.02,
        )
        c.sectors = {
            "industry": Sector(output_base=gdp * 0.4, productivity=1.0),
            "services": Sector(output_base=gdp * 0.6, productivity=1.0),
        }
        db_session.add(c)
        countries.append(c)
    db_session.commit()
    return GameWorld.from_session(db_session, start_date=date(1991, 1, 1))


def test_30_day_world_simulation(seeded_world):
    for _ in range(30):
        seeded_world.run_tick()
    for c in seeded_world.all_countries():
        assert math.isfinite(c.gdp_usd) and c.gdp_usd > 0, f"{c.id} gdp invalid"
        assert c.public_debt_usd < 5 * c.gdp_usd, f"{c.id} debt unbounded"
        assert 0 <= c.approval <= 100, f"{c.id} approval out of range"
