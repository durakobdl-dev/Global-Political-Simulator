import math

import pytest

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


def test_debt_never_negative_surplus_goes_to_reserves(db_session):
    """Вариант А: долг не ниже 0, surplus гасит долг, остаток — в резерв."""
    from app.services.economy.budget import update_budget_debt

    # surplus tick: tax 25% of 1e12 = 0.25e12 revenue > 0.14e12 spend.
    c = Country(id="QA", name="Qatar", gdp_usd=1e12,
                public_debt_usd=0.05e12, tax_rate_pct=25.0)
    db_session.add(c)
    db_session.commit()
    update_budget_debt(c)
    # raw_new_debt = 0.05e12 - 0.11e12 + 0.0005e12 < 0 -> floored to 0
    assert c.public_debt_usd == pytest.approx(0.0)
    # excess = (revenue - expenditure) - debt - interest
    expected_reserve = (0.25e12 - 0.14e12) - 0.05e12 - 0.01 * 0.05e12
    assert c.reserves_usd == pytest.approx(expected_reserve)


def test_surplus_below_debt_pays_down_not_reserves(db_session):
    from app.services.economy.budget import update_budget_debt

    c = Country(id="SA", name="Saudi Arabia", gdp_usd=1e12,
                public_debt_usd=0.30e12, tax_rate_pct=25.0)
    db_session.add(c)
    db_session.commit()
    update_budget_debt(c)
    # raw_new_debt = 0.30e12 - 0.11e12 + 0.003e12 = 0.193e12 > 0
    expected = 0.30e12 - (0.25e12 - 0.14e12) + 0.01 * 0.30e12
    assert c.public_debt_usd == pytest.approx(expected)
    assert c.reserves_usd == pytest.approx(0.0)


def test_surplus_reserves_deterministic_30_ticks(db_session):
    """Same inputs -> bit-identical outcome (no RNG in the budget path)."""
    from app.services.economy.budget import update_budget_debt

    def run():
        c = Country(id="QA", name="Qatar", gdp_usd=1e12,
                    public_debt_usd=0.05e12, tax_rate_pct=25.0)
        db_session.add(c)
        db_session.commit()
        for _ in range(30):
            update_budget_debt(c)
        return (c.public_debt_usd, c.reserves_usd)

    d1, r1 = run()
    db_session.query(Country).delete()
    db_session.commit()
    d2, r2 = run()
    assert d1 == d2 and r1 == r2
    assert d1 >= 0.0 and math.isfinite(r1)


def test_deficit_still_grows_debt(db_session):
    from app.services.economy.budget import update_budget_debt

    c = Country(id="GR", name="Greece", gdp_usd=1.0e12,
                public_debt_usd=0.5e12, tax_rate_pct=5.0)
    db_session.add(c)
    db_session.commit()
    before = c.public_debt_usd
    update_budget_debt(c)
    # low tax -> deficit: debt grows, reserves untouched
    assert c.public_debt_usd > before
    assert c.reserves_usd == pytest.approx(0.0)
