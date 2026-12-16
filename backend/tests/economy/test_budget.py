import math

from app.models.country import Country


def test_30_tick_debt_bound(db_session):
    from app.simulation.world.game_world import GameWorld

    us = Country(
        id="US", name="United States", population=253_000_000,
        gdp_usd=6.4e12, public_debt_usd=3.745e12, tax_rate_pct=25.0,
    )
    db_session.add(us)
    db_session.commit()
    world = GameWorld.from_session(db_session)
    country_map = {"US": world.get("US")}
    for _ in range(30):
        world.run_economy_tick({}, country_map)
        c = world.get("US")
        assert math.isfinite(c.public_debt_usd)
        assert c.public_debt_usd < 5 * c.gdp_usd


def test_austerity_when_debt_over_90_pct_gdp(db_session):
    from app.services.economy.budget import update_budget_debt

    c = Country(id="GR", name="Greece", gdp_usd=1.0e12,
                public_debt_usd=1.2e12, tax_rate_pct=25.0)
    db_session.add(c)
    db_session.commit()
    before = c.public_debt_usd
    update_budget_debt(c)
    # austerity caps deficit at 0; only daily interest accrues
    assert c.public_debt_usd <= before + 0.01 * before
    assert c.public_debt_usd < 5 * c.gdp_usd
