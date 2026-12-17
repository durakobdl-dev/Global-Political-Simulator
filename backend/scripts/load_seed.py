"""Load data/historical/countries_1991.json into the DB.

Rejects records that contain numeric fields without a data_source entry.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.db import SessionLocal  # noqa: E402
from app.models.country import Country  # noqa: E402
from app.services.economy.gdp import sectors_from_payload  # noqa: E402

SEED_PATH = Path(__file__).resolve().parents[1] / "data" / "historical" / "countries_1991.json"

NUMERIC_FIELDS = [
    "population", "gdp_usd", "gdp_per_capita_usd", "gov_budget_usd",
    "public_debt_usd", "inflation_pct", "unemployment_pct",
    "food_index", "health_index", "education_index", "corruption_index",
    "approval", "tax_rate_pct", "rd_share",
]


class SeedDataError(ValueError):
    pass


def validate_seed(seed: dict) -> None:
    for cid, rec in seed.items():
        sources = rec.get("data_source") or {}
        for field in NUMERIC_FIELDS:
            if field in rec and rec[field] is not None and field not in sources:
                raise SeedDataError(f"{cid}.{field} has a value but no data_source entry")


def load_seed(session, seed: dict) -> int:
    validate_seed(seed)
    count = 0
    for cid, rec in seed.items():
        payload = {k: v for k, v in rec.items() if k != "sectors"}
        existing = session.get(Country, cid)
        if existing is None:
            country = Country(**payload)
        else:
            for k, v in payload.items():
                setattr(existing, k, v)
            country = existing
        country.sectors = sectors_from_payload(rec.get("sectors") or {})
        if country is not existing:
            session.add(country)
        count += 1
    session.commit()
    return count


def main():
    with open(SEED_PATH, encoding="utf-8") as fh:
        seed = json.load(fh)
    session = SessionLocal()
    try:
        n = load_seed(session, seed)
        print("loaded", n, "countries")
    finally:
        session.close()


if __name__ == "__main__":
    main()
