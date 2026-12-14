from app.models import Country


def test_country_crud_and_source_roundtrip(db_session):
    c = Country(
        id="US", name="United States", gdp_usd=6.4e12,
        data_source={"gdp_usd": "US BEA 1991"}, confidence_level=0.95,
    )
    db_session.add(c)
    db_session.commit()
    got = db_session.get(Country, "US")
    assert got.data_source["gdp_usd"] == "US BEA 1991"
    assert got.confidence_level == 0.95
    assert got.is_player is False


def test_country_is_player_flag(db_session):
    c = Country(id="RU", name="Russia", is_player=True)
    db_session.add(c)
    db_session.commit()
    assert db_session.get(Country, "RU").is_player is True
