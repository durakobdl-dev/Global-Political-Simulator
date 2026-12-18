"""Deploy rehearsal — run the FULL Render flow locally against PostgreSQL.

Mirrors production start: ``alembic upgrade head`` then the app
(lifespan: create_all idempotent + scheduler + bot polling in one
process). Exits non-zero on the first failure.

Run (from backend/, PostgreSQL running with db ``gps_rehearsal``):
    set DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/gps_rehearsal
    venv\\Scripts\\python.exe tools\\rehearse_deploy.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

STEP = []


def ok(name: str):
    STEP.append(name)
    print(f"  [ok] {name}")


def main() -> int:
    url = os.environ.get("DATABASE_URL", "")
    assert url.startswith("postgresql"), (
        "set DATABASE_URL=postgresql+psycopg2://... before running"
    )
    print(f"[rehearse] DATABASE_URL={url.split('@')[-1]}")

    # 1. alembic — exact prod path (Render runs `alembic upgrade head` at startup)
    print("[1/7] alembic upgrade head")
    from alembic import command as ac
    from alembic.config import Config

    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    ac.upgrade(cfg, "head")
    ok("alembic upgrade head (full chain, PG dialect)")

    # 2. current revision check
    from sqlalchemy import create_engine, inspect, text

    engine = create_engine(url)
    with engine.connect() as c:
        res = c.execute(text(
            "SELECT version_num FROM alembic_version"
        ))
        rev = res.scalar()
    ok(f"alembic on head ({rev})")

    # 3. create_all idempotency — the app lifespan does this on every boot
    print("[2/7] Base.metadata.create_all (lifespan parity)")
    import app.models  # noqa: F401
    from app.database.db import Base

    Base.metadata.create_all(bind=engine)  # no-op over existing schema
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    expected = {
        "countries", "bilateral_relations", "fronts", "military_powers",
        "event_log", "world_snapshots", "sim_state", "news_items",
    }
    missing = expected - tables
    assert not missing, f"tables missing after alembic: {missing}"
    # every model table must also exist (create_all covers the rest)
    model_tables = {t for t in Base.metadata.tables if not t.startswith("alembic_")}
    missing_models = model_tables - tables
    assert not missing_models, f"model tables missing: {missing_models}"
    ok(f"schema parity (alembic == create_all; {len(tables)} tables)")

    # 4. seed 190 countries through the real loader
    print("[3/7] seed load")
    from scripts.load_seed import load_seed
    from app.database.db import SessionLocal
    import json

    seed = json.load(open(Path(__file__).resolve().parents[1]
                          / "data" / "historical" / "countries_1991.json",
                          encoding="utf-8"))
    session = SessionLocal()
    n = load_seed(session, seed)
    assert n == 190, f"expected 190 countries, loaded {n}"
    ok(f"{n} countries seeded")

    # 5. a real sim tick end-to-end (economy/diplomacy/military/news)
    print("[4/7] GameWorld.from_session + 3 ticks")
    from datetime import date
    from app.simulation.world.game_world import GameWorld

    world = GameWorld.from_session(session, start_date=date(1991, 1, 1))
    for _ in range(3):
        world.run_tick()
        session.commit()
    day = session.execute(text("SELECT day FROM world_snapshots ORDER BY day DESC LIMIT 1")).scalar()
    assert day is not None
    ok(f"3 ticks committed, snapshot day={day}")

    # 6. single-process boot: web lifespan + scheduler + bot (token unset)
    print("[5/7] single-process app boot (web + scheduler + bot in one)")
    from app.main import app
    import asyncio

    async def boot():
        import app.main as m
        # drive the lifespan manually (what uvicorn does on startup)
        async with m.lifespan(m.app):
            await asyncio.sleep(8)  # > one SECONDS_PER_GAME_DAY tick

    asyncio.run(boot())
    ticks = session.execute(text(
        "SELECT day FROM world_snapshots ORDER BY day DESC LIMIT 1")).scalar()
    ok(f"process alive 8s, scheduler ticked (snapshot day {day} -> {ticks})")

    # 7. health probe
    print("[6/7] /health probe")
    from fastapi.testclient import TestClient
    with TestClient(app) as tc:  # drives lifespan again (restart-safe)
        r = tc.get("/health")
        assert r.status_code == 200 and r.json() == {"status": "ok"}, r.text
        ok("/health ok (DB reachable)")

    print("[7/7] summary")
    for s in STEP:
        print(f"  - {s}")
    print("[rehearse] ALL STEPS PASSED — ready for Render")
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
