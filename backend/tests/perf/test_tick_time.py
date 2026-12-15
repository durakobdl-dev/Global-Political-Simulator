"""Performance budget: 30 full ticks with 190 countries < 10.0s.

If this exceeds the budget, add DB indexes:
- countries(is_player)
- bilateral_relations(a_id, b_id) -- already has unique constraint
- news_items(day)
"""
import time
import pytest

from app.models.country import Country
from app.services.economy.gdp import Sector
from app.simulation.world.game_world import GameWorld


@pytest.fixture
def world_190_countries(db_session):
    """190 minimal countries with sector data so economy tick moves GDP."""
    countries = []
    for i in range(190):
        code = f"C{i:04d}"  # 4-char safe ISO style IDs (PK widened to String(4))
        gdp = 1e11 * (1 + i * 0.05)  # spread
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
    return GameWorld.from_session(db_session, start_date=__import__('datetime').date(1991, 1, 1))


def test_30_ticks_under_budget(world_190_countries):
    t0 = time.perf_counter()
    for _ in range(30):
        world_190_countries.run_tick()
    elapsed = time.perf_counter() - t0
    assert elapsed < 10.0, f"30 ticks took {elapsed:.2f}s > 10.0s budget"
