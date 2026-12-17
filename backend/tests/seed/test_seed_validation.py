import json
from pathlib import Path

import pytest

from app.models.country import Country
from scripts.load_seed import SeedDataError, load_seed, validate_seed

SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "historical" / "countries_1991.json"


@pytest.fixture(scope="module")
def seed():
    with open(SEED_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def test_seed_covers_world(seed):
    assert len(seed) >= 190


def test_us_1991_gdp_within_cited_range(seed):
    us = seed["US"]
    assert 6.2e12 <= us["gdp_usd"] <= 6.6e12  # BEA 1991 nominal
    assert us["data_source"]["gdp_usd"].startswith("US BEA")


def test_all_numeric_fields_have_sources(seed):
    for rec in seed.values():
        sources = rec.get("data_source") or {}
        for field, val in rec.items():
            if isinstance(val, (int, float)) and field not in ("confidence_level",):
                assert field in sources, f"{rec['id']}.{field} has no source"


def test_validate_rejects_orphan_numbers():
    bad = {
        "XX": {
            "id": "XX", "name": "X",
            "population": 1000, "gdp_usd": 1e9,
            "data_source": {"population": "test"},
            "confidence_level": 0.9,
        }
    }
    with pytest.raises(SeedDataError):
        validate_seed(bad)


def test_load_populates_countries(db_session, seed):
    n = load_seed(db_session, seed)
    assert n >= 190
    assert db_session.query(Country).count() >= 190
    us = db_session.get(Country, "US")
    assert 6.2e12 <= us.gdp_usd <= 6.6e12


def test_seed_records_have_sectors_covering_gdp(seed):
    """Every record carries sectors whose base output sums to its gdp_usd,
    so the tick's compute_gdp keeps the 1991 GDP intact at start."""
    from app.services.economy.gdp import sectors_from_payload
    for rec in seed.values():
        sectors = rec.get("sectors")
        assert sectors, f"{rec['id']} has no sectors"
        total = sum(s.output_base * s.productivity for s in sectors_from_payload(sectors).values())
        assert total == pytest.approx(rec["gdp_usd"], rel=1e-9), rec["id"]


def test_load_seed_normalizes_sectors(db_session, seed):
    """load_seed writes sectors as Sector instances; after commit +
    expire + re-fetch the column's result-processor turns the JSON back
    into Sector objects (the regression the original in-memory attr bug
    was named after)."""
    from app.services.economy.gdp import Sector

    load_seed(db_session, seed)
    # Force a re-fetch so the DB -> Python conversion path is exercised.
    db_session.expire_all()
    us = db_session.get(Country, "US")
    assert set(us.sectors) == {"agriculture", "industry", "services"}
    assert isinstance(us.sectors["services"], Sector), \
        "fetched Country has sectors as Sector instances"


def test_sectors_survive_commit_and_refetch(db_session, seed):
    """Original bug: sectors were an in-memory attr, so commit() +
    session.get() lost them (AttributeError / empty dict). As a real
    column they must survive the round trip."""
    from app.services.economy.gdp import Sector

    load_seed(db_session, seed)
    db_session.commit()
    db_session.expire_all()
    us = db_session.get(Country, "US")
    assert us.sectors, "US sectors were lost after commit + re-fetch"
    assert isinstance(us.sectors["industry"], Sector)
