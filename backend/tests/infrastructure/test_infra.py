"""Tests for infrastructure engine (Phase 9.1)."""


def test_invest_bounded_at_100(db_session, world):
    from app.models.country import Country
    from app.services.infrastructure.engine import invest_infra
    from app.models.infrastructure import Infrastructure
    from app.models.energy import EnergyProfile

    db_session.add(Country(id="US", name="United States", gdp_usd=6.4e12,
                            gov_budget_usd=1e12, health_index=50.0,
                            education_index=50.0))
    db_session.commit()

    for _ in range(1000):
        invest_infra(db_session, "US", "logistics", 1e9)
    infra = db_session.get(Infrastructure, "US")
    assert infra is not None
    assert 0 <= infra.logistics <= 100


def test_invest_creates_and_grows(db_session):
    from app.models.country import Country
    from app.services.infrastructure.engine import invest_infra
    from app.models.infrastructure import Infrastructure

    db_session.add(Country(id="DE", name="Germany", gdp_usd=1e12,
                            gov_budget_usd=1e11))
    db_session.commit()
    gain = invest_infra(db_session, "DE", "grid", 1e9)
    assert gain > 0
    infra = db_session.get(Infrastructure, "DE")
    assert infra.grid > 0


def test_trade_multiplier_logistics(db_session):
    from app.models.country import Country
    from app.services.infrastructure.engine import invest_infra, trade_multiplier
    from app.models.infrastructure import Infrastructure

    db_session.add(Country(id="JP", name="Japan", gdp_usd=3e12))
    db_session.commit()
    # baseline: no infra -> 1.0
    assert trade_multiplier("JP", infrastructure_map=None) == 1.0
    for _ in range(50):
        invest_infra(db_session, "JP", "logistics", 1e10)
    infra = db_session.get(Infrastructure, "JP")
    assert infra.logistics > 0
    assert trade_multiplier("JP", infrastructure_map={"JP": infra}) > 1.0


def test_yearly_tick_feeds_health_education(db_session):
    from app.models.country import Country
    from app.services.infrastructure.engine import invest_infra, yearly_infra_tick
    from app.models.infrastructure import Infrastructure

    db_session.add(Country(id="FR", name="France", gdp_usd=1.2e12,
                            health_index=50.0, education_index=50.0))
    db_session.commit()
    for _ in range(10):
        invest_infra(db_session, "FR", "hospitals", 1e10)
        invest_infra(db_session, "FR", "schools", 1e10)
    country = db_session.get(Country, "FR")
    country.infrastructure = db_session.get(Infrastructure, "FR")
    yearly_infra_tick(country)
    assert country.health_index > 50.0
    assert country.education_index > 50.0
    # bounded 0..100
    assert 0 <= country.health_index <= 100
    assert 0 <= country.education_index <= 100
