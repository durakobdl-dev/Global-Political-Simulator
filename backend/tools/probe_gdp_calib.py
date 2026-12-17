"""Calibration probe: annual GDP growth per development band on the full
190-country 1991 seed.

Runs 365 daily ticks in an isolated in-memory DB (never touches the dev
data/gps.db) and reports year-growth by band (developed gdp_pp >= 15k vs
developing < 15k) plus top-5 of each band. Run:
  venv\\Scripts\\python.exe tools/probe_gdp_calib.py
"""
import json
import sys
import uuid
from datetime import date
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.db import Base
from app.models.country import Country
from app.services.economy.gdp import sectors_from_payload
from app.simulation.world.game_world import GameWorld

SEED_PATH = BACKEND / "data" / "historical" / "countries_1991.json"
BAND = 15_000.0  # same band split as the tech cap calibration


def main():
    name = f"gpscalib-{uuid.uuid4().hex}"
    engine = create_engine(
        f"sqlite:///file:{name}?mode=memory&cache=shared&uri=True",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()

    recs = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    for rec in recs.values():
        payload = {k: v for k, v in rec.items() if k != "sectors"}
        c = Country(**payload)
        c.sectors = sectors_from_payload(rec.get("sectors") or {})
        session.add(c)
    session.commit()
    print(f"Loaded {len(recs)} countries from {SEED_PATH.name}")

    before = {c.id: (c.gdp_usd or 0.0, c.gdp_per_capita_usd or 0.0)
              for c in session.query(Country).all()}

    world = GameWorld.from_session(session, start_date=date(2010, 1, 1))
    for _ in range(365):
        world.run_tick()

    after = {c.id: c.gdp_usd or 0.0 for c in session.query(Country).all()}

    dev, devg = [], []
    for cid, (g, pp) in before.items():
        growth = (after[cid] / g - 1.0) * 100 if g else 0.0
        (dev if pp >= BAND else devg).append((cid, g, pp, growth))
    dev.sort(key=lambda x: -x[1])
    devg.sort(key=lambda x: -x[1])

    def stats(rows, label):
        if not rows:
            return
        gs = [r[3] for r in rows]
        print(f"{label}: n={len(rows)} min={min(gs):.1f}% "
              f"med={sorted(gs)[len(gs)//2]:.1f}% max={max(gs):.1f}%")
    for cid, g, pp, gr in dev[:5]:
        print(f"  DEVELOPED top-5  {cid:<4} gdp_pp={pp:>10.0f}  "
              f"before ${g:,.0f}  -> after ${after[cid]:,.0f}  "
              f"(+{gr:.1f}%)")
    for cid, g, pp, gr in devg[:5]:
        print(f"  DEVELOPING top-5 {cid:<4} gdp_pp={pp:>10.0f}  "
              f"before ${g:,.0f}  -> after ${after[cid]:,.0f}  "
              f"(+{gr:.1f}%)")
    stats(dev, "DEVELOPED band (gdp_pp >= 15k) annual growth")
    stats(devg, "DEVELOPING band (gdp_pp < 15k)  annual growth")
    engine.dispose()


if __name__ == "__main__":
    main()
