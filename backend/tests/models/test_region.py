from app.models import Country, Region


def test_region_weights_normalized(db_session):
    db_session.add(Country(id="US", name="United States"))
    db_session.add_all([
        Region(id="US:0", country_id="US", name="Northeast", weight=0.6),
        Region(id="US:1", country_id="US", name="South", weight=0.4),
    ])
    db_session.commit()
    total = db_session.query(Region).filter_by(country_id="US") \
        .with_entities(Region.weight).all()
    weights = [w for (w,) in total]
    assert abs(sum(weights) - 1.0) < 1e-9
