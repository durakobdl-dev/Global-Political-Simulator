from app.models.country import Country
from app.models.technology import Technology
from app.services.economy.gdp import Sector, compute_gdp
from app.services.technology.engine import invest_rd, tech_multiplier


def _get_us(db_session):
    c = db_session.query(Country).filter_by(id="US").first()
    return c


def test_rd_investment_advances_level(db_session):
    country = Country(id="US", name="United States", gdp_usd=6.4e12,
                      gov_budget_usd=1e12,
                      population=250_000_000,
                      rd_share=0.05)
    country._session = db_session
    db_session.add(country)
    db_session.commit()
    invest_rd(country, rd_share=0.05)
    tech = db_session.query(Technology).filter_by(country_id="US").first()
    assert tech is not None
    before = tech.level
    # threshold for level 1 is 1e9; points per domain = 1e12*0.05/4 = 1.25e10 → ≥ advance
    assert before >= 1
    for _ in range(200):
        invest_rd(country, rd_share=0.05)
    after = db_session.query(Technology).filter_by(country_id="US").first().level
    assert after > before  # monotone progress


def test_multiplier_capped(db_session):
    country = Country(id="US", name="United States", gdp_usd=6.4e12,
                      gov_budget_usd=1e12, population=250_000_000)
    country._session = db_session
    country.sectors = {"industry": Sector(output_base=1.0e12, productivity=1.0)}
    db_session.add(country)
    db_session.commit()
    db_session.add(Technology(country_id="US", name="x", level=99))
    db_session.commit()
    assert tech_multiplier(db_session, "US") <= 1.5
    gdp = compute_gdp(country, country.sectors, tech_multiplier(db_session, "US"))
    assert gdp > 0
