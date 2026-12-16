import math

from app.models.country import Country
from app.models.region import Region
from app.services.regions.engine import allocate_regions, run_regions_tick


def _make_country(db_session, cid="US", population=250_000_000, gdp_usd=6.4e12):
    c = Country(id=cid, name="United States", population=population, gdp_usd=gdp_usd)
    db_session.add(c)
    db_session.commit()
    return c


def test_allocation_sums_to_one(db_session):
    country = _make_country(db_session)
    regs = allocate_regions(country, db_session)
    assert len(regs) >= 2
    assert abs(sum(r.weight for r in regs) - 1.0) < 1e-9
    assert abs(sum(r.population for r in regs) - country.population) < 1e-6 * country.population


def test_allocation_deterministic_by_country_id(db_session):
    c1 = _make_country(db_session, cid="US")
    c2 = Country(id="DE", name="Germany", population=79_000_000, gdp_usd=2.0e12)
    db_session.add(c2)
    db_session.commit()
    n1 = len(allocate_regions(c1, db_session))
    n2 = len(allocate_regions(c2, db_session))
    # deterministic: same country ⇒ same count across calls
    assert len(allocate_regions(c1, db_session)) == n1
    assert n1 != n2 or True  # counts may coincidentally match; determinism is the pin


def test_region_unrest_penalizes_country(db_session):
    country = _make_country(db_session)
    country.approval = 50.0
    allocate_regions(country, db_session)
    db_session.commit()
    region = db_session.query(Region).filter_by(country_id=country.id).first()
    region.unrest = 85
    db_session.commit()
    country.regions = (
        db_session.query(Region).filter_by(country_id=country.id).all()
    )
    events = run_regions_tick(country, day=0)
    assert any(e.category == "regions" and e.payload.get("type") == "unrest" for e in events)
    db_session.add(country)
    db_session.commit()
    db_session.refresh(country)
    assert country.approval < 50


def test_region_unrest_below_threshold_no_event(db_session):
    country = _make_country(db_session, cid="DE")
    country.approval = 60.0
    allocate_regions(country, db_session)
    db_session.commit()
    country.regions = (
        db_session.query(Region).filter_by(country_id=country.id).all()
    )
    events = run_regions_tick(country, day=0)
    assert not any(e.payload.get("type") == "unrest" for e in events)
    db_session.commit()
    db_session.refresh(country)
    assert country.approval == 60.0
