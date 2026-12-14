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
