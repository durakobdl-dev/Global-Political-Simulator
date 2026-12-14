from app.models.energy import EnergyProfile
from app.services.energy.engine import balance_energy


def test_blackout_event_on_deficit(db_session):
    db_session.add(EnergyProfile(country_id="US", demand_tw=4.0, capacity_tw=2.0))
    db_session.commit()
    events = balance_energy(db_session, "US")
    assert any(e.payload.get("type") == "blackout" for e in events)


def test_no_blackout_when_surplus(db_session):
    db_session.add(EnergyProfile(country_id="DE", demand_tw=2.0, capacity_tw=4.0))
    db_session.commit()
    events = balance_energy(db_session, "DE")
    assert all(e.payload.get("type") != "blackout" for e in events)


def test_price_index_rises_on_deficit(db_session):
    db_session.add(EnergyProfile(country_id="FR", demand_tw=5.0, capacity_tw=2.0,
                                 price_index=1.0))
    db_session.commit()
    balance_energy(db_session, "FR")
    profile = db_session.get(EnergyProfile, "FR")
    assert profile.price_index > 1.0


def test_price_index_recovers_on_surplus(db_session):
    db_session.add(EnergyProfile(country_id="JP", demand_tw=1.0, capacity_tw=4.0,
                                 price_index=1.5))
    db_session.commit()
    balance_energy(db_session, "JP")
    profile = db_session.get(EnergyProfile, "JP")
    assert profile.price_index < 1.5
