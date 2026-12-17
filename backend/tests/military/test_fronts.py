"""S2: Front model — one active war line per at-war pair."""
from app.database.db import Base
from app.models.military import Front


def test_fronts_table_registered():
    assert "fronts" in Base.metadata.tables


def test_front_fields(db_session):
    from app.models.country import Country
    for cid in ("AL", "BL"):
        db_session.add(Country(id=cid, name=cid))
    db_session.commit()
    f = Front(att_id="AL", def_id="BL", progress=10.0, started_day=5)
    db_session.add(f)
    db_session.commit()
    got = db_session.get(Front, f.id)
    assert got.att_id == "AL" and got.def_id == "BL"
    assert got.progress == 10.0
    assert got.started_day == 5
    assert got.last_battle_day == 0
    assert got.stall_days == 0
