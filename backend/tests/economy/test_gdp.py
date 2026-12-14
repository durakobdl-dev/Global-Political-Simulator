from app.models.country import Country
from app.services.economy.gdp import Sector, compute_gdp


def test_gdp_formula(db_session):
    country = Country(id="US", name="United States", population=253_000_000)
    country.sectors = {
        "industry": Sector(output_base=2.0e12, productivity=1.1),
        "services": Sector(output_base=4.0e12, productivity=1.0),
    }
    gdp = compute_gdp(country, country.sectors, tech_mult=1.0)
    assert gdp == 2.0e12 * 1.1 + 4.0e12
    assert gdp == compute_gdp(country, country.sectors, 1.0)  # deterministic


def test_gdp_tech_multiplier(db_session):
    country = Country(id="DE", name="Germany")
    sectors = {"industry": Sector(output_base=1.0e12, productivity=1.0)}
    base = compute_gdp(country, sectors, 1.0)
    assert compute_gdp(country, sectors, 2.0) == 2.0 * base
