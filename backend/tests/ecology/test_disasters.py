from app.models.country import Country
from app.models.ecology import Ecology
from app.services.ecology.engine import roll_disaster


def test_disaster_deterministic_with_seed(world):
    world.session.add(Country(
        id="RU", name="Russia", gdp_usd=2.6e11, food_index=80.0,
        health_index=80.0))
    world.session.commit()
    world.session.add(Ecology(country_id="RU", disaster_risk=0.1))
    world.session.commit()

    r1 = roll_disaster(world, day=42, seed_base="W1:RU")
    r2 = roll_disaster(world, day=42, seed_base="W1:RU")
    assert (r1 is None) == (r2 is None)
    if r1 is not None:
        assert r1.payload == r2.payload

    world.get("RU").food_index = 20
    world.session.commit()
    famine = roll_disaster(world, day=43, seed_base="W1:RU")
    assert famine is not None and famine.payload["type"] == "famine"
