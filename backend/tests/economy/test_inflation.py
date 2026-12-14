from app.models.country import Country
from app.services.economy.inflation import update_inflation


def test_inflation_bounds(db_session):
    c = Country(id="BR", name="Brazil", gdp_usd=3.9e11,
                inflation_pct=0.0, unemployment_pct=10.0)
    db_session.add(c)
    db_session.commit()
    for _ in range(50):
        c.inflation_pct += 2
        update_inflation(c)
        assert -5 <= c.inflation_pct <= 100


def test_inflation_crisis_event(db_session):
    c = Country(id="HU", name="Hungary", gdp_usd=3.5e10,
                inflation_pct=60.0, unemployment_pct=12.0)
    db_session.add(c)
    db_session.commit()
    events = update_inflation(c)
    assert any(e.category == "economy" and e.payload.get("type") == "inflation_crisis"
               for e in events)


def test_low_unemployment_lifts_inflation(db_session):
    c = Country(id="CH", name="Switzerland", gdp_usd=2.5e11,
                inflation_pct=5.0, unemployment_pct=1.0)
    db_session.add(c)
    db_session.commit()
    update_inflation(c)
    assert c.inflation_pct > 5.0
