from app.models.country import Country
from app.models.technology import Technology
from app.services.economy.gdp import Sector, compute_gdp
from app.services.technology.engine import invest_rd, tech_multiplier


def _build_country_map(countries):
    """Build a country_map dict from a list of Country objects."""
    return {c.id: c for c in countries}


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
