from app.models.country import Country
from app.models.technology import Technology
from app.services.economy.gdp import Sector, compute_gdp
from app.services.technology.engine import (invest_rd, tech_multiplier,
                                             TECH_CAP_DEVELOPED,
                                             TECH_CAP_DEVELOPING)


def _build_country_map(countries):
    """Build a country_map dict from a list of Country objects."""
    return {c.id: c for c in countries}


def _country_with_levels(db_session, cid, gdp_pp, total_level):
    """Country with ``total_level`` split across its 4 baseline domains."""
    country = Country(id=cid, name=cid, gdp_usd=1e12,
                      population=10_000_000,
                      gdp_per_capita_usd=gdp_pp,
                      gov_budget_usd=2e11)
    db_session.add(country)
    db_session.commit()
    base = total_level // 4
    domains = []
    for i, name in enumerate(("industry", "services", "agriculture", "energy")):
        lvl = base + (1 if i < total_level % 4 else 0)
        t = Technology(country_id=cid, name=name, level=lvl, research_points=0.0)
        db_session.add(t)
        domains.append(t)
    db_session.commit()
    country.technology_domains = domains
    return country, _build_country_map([country])


def test_tech_cap_developed(db_session):
    """gdp_pp >= 15k -> cap 1.04 (+4%/yr, target band 2-5%)."""
    country, cm = _country_with_levels(db_session, "US", 25_000.0, 40)
    assert TECH_CAP_DEVELOPED == 1.04
    assert tech_multiplier("US", country_map=cm) == TECH_CAP_DEVELOPED


def test_tech_cap_developing(db_session):
    """gdp_pp < 15k -> cap 1.12 (+12%/yr, target band 10-15%)."""
    country, cm = _country_with_levels(db_session, "IN", 5_000.0, 40)
    assert tech_multiplier("IN", country_map=cm) == TECH_CAP_DEVELOPING


def test_tech_cap_boundary(db_session):
    """Exactly 15k gdp_pp counts as developed."""
    country, cm = _country_with_levels(db_session, "BR", 15_000.0, 40)
    assert tech_multiplier("BR", country_map=cm) == TECH_CAP_DEVELOPED


def test_tech_cap_low_levels_below_cap(db_session):
    """Levels sum 5 -> 1.10, no cap applied (same as before)."""
    country, cm = _country_with_levels(db_session, "UA", 5_000.0, 5)
    assert tech_multiplier("UA", country_map=cm) == 1.10


def test_rd_investment_advances_level(db_session):
    country = Country(id="US", name="United States", gdp_usd=6.4e12,
                      gov_budget_usd=1e12,
                      population=250_000_000,
                      rd_share=0.05)
    db_session.add(country)
    db_session.commit()
    # Ensure technology domains exist on this country
    from sqlalchemy.orm import Session as SessionType
    tech_domains = []
    for name in ("industry", "services", "agriculture", "energy"):
        t = Technology(country_id="US", name=name, level=0, research_points=0.0)
        db_session.add(t)
        tech_domains.append(t)
    db_session.commit()
    # Build country_map with the country that has tech domains attached
    country_map = _build_country_map([country])
    # Attach technology domains to the country object for in-memory access
    country.technology_domains = tech_domains
    # Now test invest_rd with country_map
    invest_rd(country, rd_share=0.05, country_map=country_map)
    # After R&D, check the technology level advanced
    tech = db_session.query(Technology).filter_by(country_id="US").first()
    assert tech is not None
    before = tech.level
    # threshold for level 1 is 1e9; points per domain = 1e12*0.05/4 = 1.25e10 → ≥ advance
    assert before >= 1, f"Expected level >= 1, got {before}"
    for _ in range(200):
        invest_rd(country, rd_share=0.05, country_map=country_map)
    after = db_session.query(Technology).filter_by(country_id="US").first().level
    assert after > before  # monotone progress


def test_multiplier_capped(db_session):
    country = Country(id="US", name="United States", gdp_usd=6.4e12,
                      gov_budget_usd=1e12, population=250_000_000)
    country._session = db_session
    country.sectors = {"industry": Sector(output_base=1.0e12, productivity=1.0)}
    db_session.add(country)
    db_session.commit()
    # Build country_map
    from tests.technology.test_tech import _build_country_map
    country_map = _build_country_map([country])
    # Test tech_multiplier with country_map
    result = tech_multiplier("US", country_map=country_map)
    assert result <= 1.5, f"Expected multiplier <= 1.5, got {result}"
    gdp = compute_gdp(country, country.sectors, tech_multiplier("US", country_map=country_map))
    assert gdp > 0
