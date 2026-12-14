from app.models.country import Country
from app.services.economy.trade import apply_trade


def test_trade_symmetry(db_session):
    a = Country(id="US", name="United States", gdp_usd=6.4e12)
    b = Country(id="JP", name="Japan", gdp_usd=3.44e12)
    db_session.add_all([a, b])
    db_session.commit()
    apply_trade(a, [b])
    apply_trade(b, [a])
    db_session.refresh(a)
    db_session.refresh(b)
    assert a.trade_balance + b.trade_balance == 0  # closed system


def test_trade_flow_direction_by_gdp(db_session):
    a = Country(id="US", name="United States", gdp_usd=6.4e12)
    b = Country(id="GR", name="Greece", gdp_usd=9.0e10)
    db_session.add_all([a, b])
    db_session.commit()
    apply_trade(a, [b])
    db_session.refresh(a)
    assert a.trade_balance > 0  # bigger economy is the net exporter
