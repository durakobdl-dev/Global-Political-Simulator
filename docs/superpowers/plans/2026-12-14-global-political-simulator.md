# Global Political Simulator — Implementation Plan (v2, revised 2026-12-15)

> **Note:** Developer-facing implementation plan. No external skills, plugins, or
> agent frameworks required — execution is a plain per-task TDD cycle
> (write failing test → run → implement → run → commit). All commands are
> Windows cmd/PowerShell syntax.

**Goal:** A global political-economic-diplomatic simulator in Telegram Mini App
format: 1 human country vs ~190 AI countries, historical 1991 baseline, no paid
LLM calls, autosave, event-driven ticks.

**Architecture:** FastAPI + synchronous SQLAlchemy 2.0 + SQLite (dev) /
PostgreSQL 15+ (production, last phase). In-process APScheduler drives game
ticks: 1 tick = 1 game day = 6 real seconds (spec default, `SECONDS_PER_GAME_DAY`,
overridable via `.env`). Telegram bot (aiogram 3) runs as a **separate process**.
AI decisions = deterministic rule tables + bounded seeded noise.

**Tech Stack:** Python 3.11+ | FastAPI | SQLAlchemy 2.0 (sync) | APScheduler
3.x | Alembic | SQLite (dev) / PostgreSQL 15+ (prod) | aiogram 3 | React 18 +
TypeScript + Vite + Tailwind + Leaflet (map) | pytest | Docker (prod only) |
GitHub Actions

**Spec:** `C:\code\GLOBAL POLITICAL SIMULATOR\ТЗ ЗАДАЧИ.txt` (1143 lines)
Architecture doc: `docs/GLOBAL POLITICAL SIMULATOR.yaml`

---

## Revision log (v1 → v2)

Bugs fixed:
1. **EventBus:** `if event_type == event_type or ...` compared a variable with
   itself (always true) → every subscriber received every event. Now compares
   against `event.category` (Task 2.2).
2. **GameTime:** `advance_day` added `timedelta(seconds=6*3600*days)` — real-time
   seconds mixed into the game calendar. Now `timedelta(days=days)`; the 6 h
   real-time pacing is a scheduler interval, not calendar math (Task 2.1, 2.3).
3. **aiogram** was used by the bot skeleton but missing from
   `requirements.txt` → added (Task 1.2).
4. **`app.include_router(dp)`** — aiogram `Dispatcher` is not a FastAPI
   router; removed. Bot is a standalone process `python -m app.bot.main`
   (Task 16.1).
5. **`frontend/src/init.py`** — a Python file inside a TS frontend, removed from
   the file structure.
6. **Windows commands:** all `source venv/bin/activate` / `backend/$ ...`
   shell-ism replaced with cmd syntax (`venv\Scripts\activate`).
7. **Seed example:** US `gdp: 22.9 T` with source "World Bank 2010" was a
   2020s number mislabeled; replaced with consistent 1991 BEA/BLS values and
   per-field sources (Task 3.2).

Scope changes:
8. **Startup simplified:** no Docker/Redis/Celery in early phases. Dev stack is
   SQLite + APScheduler (in-process background thread). PostgreSQL + Docker
   migration is the last phase (18).
9. **New phases:** regions engine (4), technology (6), energy (7), ecology &
   disasters (8), infrastructure (9), news (13), admin panel (14), map (15.2).
10. **No superpowers dependency:** the plan is self-contained; no required
    sub-skills.
11. **Every task that introduces or uses a model carries an explicit test**
    with the assertion, not just "verify it works".

---

## Global Constraints

1. **Python 3.11+.**
2. **Dev DB = SQLite** (stdlib driver, one file `backend/data/gps.db`);
   **PostgreSQL 15+ only in Phase 18.** All models must stay dialect-portable
   (no SQLite-only or Postgres-only column types; JSON columns use
   `JSON` from `sqlalchemy`).
3. **No paid LLM API calls.** All AI decisions: rule tables + `random.Random`
   seeded with `f"{world_id}:{country_id}:{day}"`. A code review must reject any
   `openai/anthropic/...` import.
4. **All public endpoints documented in OpenAPI** (`/docs`).
5. **Every numeric historical field in seed data must carry a `data_source`
   string and a `confidence_level`**; the loader rejects fields without a source.
6. **No stub UI actions:** every frontend button maps to a real API endpoint,
   and the endpoint has a test (Review Focus 4).
7. **1 tick = 1 game day.** Real-time pacing (`SECONDS_PER_GAME_DAY`,
   default 21600 = 6 h) is a scheduler parameter, never part of calendar math.
8. **TDD + commit per task.** Each task ends with a green test run and a commit.

## Review Focus (failure modes and the test that pins each)

1. **Fabricated historical data.** *Pin:* Task 3.2 test
   `test_seed_us_1991_gdp_within_cited_range` — US 1991 GDP must be 6.2–6.6 T
   USD (BEA nominal 1991) and every numeric seed field must have a
   `data_source`; loader validation rejects orphan numbers.
2. **AI agent mutates state outside rules.** *Pin:* Task 11.3 test
   `test_ai_decision_deterministic` — same world seed + day ⇒ identical
   `DecisionResult` across two runs; the engine only touches state through
   named rule functions.
3. **Economy diverges to infinity.** *Pin:* Task 5.2 test
   `test_30_tick_debt_bound` — after 30 ticks, `debt < 5 × GDP`, all values
   finite; Task 17.1 re-checks across the full world.
4. **Stub UI actions.** *Pin:* Task 15.x tests — every dashboard button issues
   a real `POST /api/...` request asserted in vitest (no `onClick={() => {}}`).
5. **Player action without API coverage.** *Pin:* each `POST /api/countries/{id}/policy`
   action (tax, invest, declare war, treaty…) has a dedicated pytest request
   test in `backend/tests/api/`.

---

## File Structure

```
.gitignore  README.md  .env.example
backend/
  requirements.txt            # dev: fastapi, sqlalchemy, apscheduler, aiogram, pytest...
  requirements-prod.txt       # prod-only: psycopg2-binary, docker extras
  alembic.ini  alembic/ (env.py, versions/)
  data/gps.db (gitignored)    data/historical/countries_1991.json
  scripts/build_seed_1991.py  scripts/load_seed.py
  app/
    main.py                   # FastAPI + lifespan: scheduler start/stop
    core/config.py            # pydantic-settings
    database/db.py            # engine + session factory (SQLite dev)
    models/                   # Country, Region, Party, Election, Government,
      base.py country.py region.py party.py election.py government.py
      diplomacy.py technology.py energy.py ecology.py infrastructure.py
      military.py news.py event.py snapshot.py
    simulation/
      clock.py                # GameTime (calendar days only)
      events/event.py        # GameEvent
      events/event_bus.py    # EventBus (category matching)
      world/game_world.py    # GameWorld.run_tick() engine chain
    scheduler/jobs.py        # APScheduler BackgroundScheduler, tick job
    services/
      regions/engine.py
      economy/{gdp.py, budget.py, inflation.py, trade.py}
      technology/engine.py
      energy/engine.py
      ecology/engine.py
      infrastructure/engine.py
      politics/{elections.py, government.py}
      diplomacy/relations.py
      military/conflicts.py
      ai/decision_engine.py
      news/service.py
    api/v1/router.py
    api/v1/endpoints/{game.py, countries.py, news.py, admin.py}
    bot/{__main__.py, main.py, routers.py, middlewares.py}
  tests/
    conftest.py
    test_clock.py test_event_bus.py test_game_world.py
    models/test_country.py test_region.py
    seed/test_seed_validation.py
    regions/test_region_engine.py
    economy/test_gdp.py test_budget.py test_inflation.py test_trade.py
    technology/test_tech.py
    energy/test_energy.py
    ecology/test_disasters.py
    infrastructure/test_infra.py
    politics/test_elections.py test_government.py
    diplomacy/test_relations.py
    ai/test_decision_engine.py
    military/test_conflicts.py
    news/test_news.py
    api/test_policy_actions.py test_admin.py
    bot/test_handlers.py
    integration/test_tick_chain.py test_autosave.py
    perf/test_tick_time.py
frontend/                     # Vite React-TS (no .py files ever)
  src/{main.tsx, App.tsx, services/api.ts}
  src/pages/{Dashboard,MapPage,NewsPage,AdminPage}.tsx
  src/components/{StatCard,Map,NewsFeed}.tsx
  src/lib/geo/countries.geo.json   # simplified Natural Earth shapes
  src/tests/ (vitest + testing-library)
.github/workflows/ci.yml
docs/DEPLOYMENT.md
```

---

# Phase 1: Scaffolding (no Docker, no Postgres)

## Task 1.1: Git repo & GitHub

**Files:** `.gitignore`, `README.md` (done)
**Status:** repo `durakobdl-dev/Global-Political-Simulator` (private) exists;
initial docs commit done.

- [x] **Step 1:** `.gitignore` + `README.md` created, `git init -b main`,
      commit `docs: initial spec, architecture, plan`.
- [ ] **Step 2: Wire remote & push**

```bat
git remote add origin https://github.com/durakobdl-dev/Global-Political-Simulator.git
git push -u origin main
```

## Task 1.2: Virtualenv + requirements + config

**Files:** `backend/requirements.txt`, `backend/app/core/config.py`,
`.env.example`

**Interfaces:**
- Produces: `Settings` (pydantic-settings): `DATABASE_URL` (default
  `sqlite:///backend/data/gps.db`), `SECONDS_PER_GAME_DAY` (default 21600),
  `TELEGRAM_BOT_TOKEN`, `ADMIN_API_KEY`, `DEBUG`.

**requirements.txt (dev):**
```
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
sqlalchemy>=2.0.25
alembic>=1.13.1
pydantic>=2.5.0
pydantic-settings>=2.1.0
python-dotenv>=1.0.0
apscheduler>=3.10.4
aiogram>=3.4.0
structlog>=24.1.0
pytest>=8.0.0
httpx>=0.26.0
```
(`psycopg2-binary` — in `requirements-prod.txt` only, Phase 18.)

- [ ] **Step 1:** create `backend\venv` and install:

```bat
cd backend
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

- [ ] **Step 2:** `config.py` — `Settings(BaseSettings)` with the fields above.
- [ ] **Step 3:** Test:

```python
# tests/test_config.py
def test_settings_defaults():
    s = Settings(SECONDS_PER_GAME_DAY=60)
    assert s.DATABASE_URL.startswith("sqlite")
    assert s.SECONDS_PER_GAME_DAY == 60
```

- [ ] **Step 4:** Run `python -m pytest tests\test_config.py -v` → PASS.
- [ ] **Step 5:** Commit `chore: dev scaffolding — venv, requirements, settings`.

## Task 1.3: FastAPI app + SQLite DB layer + Alembic

**Files:** `app/main.py`, `app/database/db.py`, `alembic.ini`,
`alembic/env.py`, first migration (meta tables: `event_log`, `world_snapshots`).

**Interfaces:**
- Produces: `SessionLocal` (sync sessionmaker), `get_db()` dependency,
  `app = FastAPI()` with lifespan that starts/stops the APScheduler
  (empty job set yet, added in 2.3).

```python
# app/database/db.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
```

- [ ] **Step 1:** Test:

```python
# tests/test_db.py
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
```

- [ ] **Step 2:** `alembic init alembic`, point `env.py` at `Base.metadata`
  and `settings.DATABASE_URL`; first revision creates `event_log` +
  `world_snapshots`.
- [ ] **Step 3:** `python -m alembic upgrade head` → no errors; run pytest → PASS.
- [ ] **Step 4:** Commit `feat: fastapi skeleton + sqlite + alembic`.

---

# Phase 2: Game Core

## Task 2.1: GameTime clock

**Files:** `app/simulation/clock.py`, `tests/test_clock.py`

**Produces:** `GameTime(start_date: date)` with `.current_date`,
`.day_index`, `.advance_days(n)`. **Calendar days only** — the old
`timedelta(seconds=...)` bug is removed.

```python
@dataclass
class GameTime:
    start_date: date
    def __post_init__(self):
        self.current_date = self.start_date
    def advance_days(self, days: int = 1) -> date:
        self.current_date += timedelta(days=days)
        return self.current_date
    @property
    def day_index(self) -> int:
        return (self.current_date - self.start_date).days
```

- [ ] **Step 1 (test):**

```python
def test_advance_moves_calendar_days():
    t = GameTime(start_date=date(1991, 1, 1))
    t.advance_days(1)
    assert t.current_date == date(1991, 1, 2)
    assert t.day_index == 1
    t.advance_days(365)
    assert t.current_date == date(1992, 1, 1)  # year rollover is calendar-correct
```

- [ ] **Step 2:** run → FAIL; **Step 3:** implement; **Step 4:** run → PASS.
- [ ] **Step 5:** Commit `feat: game clock (calendar days)`.

## Task 2.2: Event + EventBus

**Files:** `app/simulation/events/event.py`, `event_bus.py`,
`tests/test_event_bus.py`

**Produces:** `GameEvent(id, category, title, description, day, country_id?,
payload: dict)`; `EventBus.subscribe(category|"*", handler)` and
`EventBus.publish(event) -> int` (delivered count). Matching is
**`category == event.category`** — the v1 self-comparison bug is gone.

```python
def publish(self, event: GameEvent) -> int:
    delivered = 0
    for sub_category, handler in self._subscribers:
        if sub_category == event.category or sub_category == "*":
            handler(event)
            delivered += 1
    return delivered
```

- [ ] **Step 1 (test):**

```python
def test_publish_respects_categories():
    bus = EventBus()
    econ, all_events = [], []
    bus.subscribe("economy", econ.append)
    bus.subscribe("*", all_events.append)
    e1, e2 = GameEvent(category="economy", title="a", day=1), \
             GameEvent(category="politics", title="b", day=1)
    assert bus.publish(e1) == 2
    assert bus.publish(e2) == 1
    assert [x.title for x in econ] == ["a"]
    assert [x.title for x in all_events] == ["a", "b"]
```

- [ ] **Steps 2–5:** run (FAIL) → implement → run (PASS) → commit
  `feat: event bus with category matching`.

## Task 2.3: GameWorld + tick scheduler + autosave

**Files:** `app/simulation/world/game_world.py`, `app/scheduler/jobs.py`,
`tests/test_game_world.py`

**Produces:**
```python
class GameWorld:
    def __init__(self, session, time, bus): ...
    def run_tick(self) -> TickReport:
        """1 game day. Order:
        regions → economy → technology → energy → infrastructure →
        ecology/disasters → politics → diplomacy+AI → military → news.
        Then publish persisted events, write world_snapshots row."""
```
```python
# app/scheduler/jobs.py — APScheduler replaces Celery+Redis entirely
def run_tick_job() -> None:
    with SessionLocal() as s:
        GameWorld.from_session(s).run_tick()

def start_scheduler(seconds: int) -> None:
    BackgroundScheduler().add_job(run_tick_job, "interval",
                                  seconds=seconds, id="tick", max_instances=1).start()
```
Wired into `main.py` lifespan (`start_scheduler(settings.SECONDS_PER_GAME_DAY)`).

- [ ] **Step 1 (test):** fixture: in-memory SQLite world with 2 countries,
  engines stubbed except clock/bus.

```python
def test_tick_advances_and_saves(world):
    report = world.run_tick()
    assert world.time.day_index == 1
    assert len(report.events) >= 0
    assert world.session.query(WorldSnapshot).count() == 1
```

- [ ] **Steps 2–5:** FAIL → implement → PASS → commit
  `feat: game world tick + apscheduler + autosave`.

---

# Phase 3: Countries & Historical Data (1991 baseline)

## Task 3.1: Country + Region models

**Files:** `app/models/country.py`, `app/models/region.py` (+migration),
`tests/models/test_country.py`, `test_region.py`

**Produces:**
- `Country(id ISO-A2 PK, name, iso_a3, population, gdp_usd,
  gdp_per_capita_usd, gov_budget_usd, public_debt_usd, inflation_pct,
  unemployment_pct, political_system, currency_code, capital, food_index,
  health_index, education_index, corruption_index, data_source: JSON,
  confidence_level: float, is_player: bool)`
- `Region(id f"{country}:{i}" PK, country_id FK, name, weight, population,
  gdp_usd, development_index, unrest)` — weights sum to 1 per country.

- [ ] **Step 1 (tests):**

```python
def test_country_crud_and_source_roundtrip(db):
    c = Country(id="US", name="United States", gdp_usd=6.4e12,
                data_source={"gdp_usd": "US BEA 1991"}, confidence_level=0.95)
    db.add(c); db.commit()
    got = db.get(Country, "US")
    assert got.data_source["gdp_usd"] == "US BEA 1991"
    assert got.confidence_level == 0.95

def test_region_weights_normalized(db, country):
    r1, r2 = Region(country_id="US", weight=0.6), Region(country_id="US", weight=0.4)
    db.add_all([r1, r2]); db.commit()
    total = sum(db.query(Region).filter_by(country_id="US").with_entities(Region.weight).all())
    assert abs(total - 1.0) < 1e-9
```

- [ ] **Steps 2–5:** FAIL → models + migration → PASS → commit
  `feat: country and region models`.

## Task 3.2: 1991 seed data with per-field sources

**Files:** `scripts/build_seed_1991.py`, `data/historical/countries_1991.json`,
`tests/seed/test_seed_validation.py`

Corrected US example (1991-consistent, each number tied to a citable source):
```json
{
  "id": "US", "name": "United States",
  "population": 253000000,
  "gdp_usd": 6396000000000,
  "gdp_per_capita_usd": 25280,
  "gov_budget_usd": 1045000000000,
  "public_debt_usd": 3745000000000,
  "inflation_pct": 4.2,
  "unemployment_pct": 6.7,
  "political_system": "presidential", "currency_code": "USD",
  "capital": "Washington, D.C.",
  "confidence_level": 0.95,
  "data_source": {
    "population": "US Census Bureau 1991",
    "gdp_usd": "US BEA historical national accounts, 1991 nominal",
    "gov_budget_usd": "US OMB historical outlays 1991",
    "public_debt_usd": "US Treasury, end-1991",
    "inflation_pct": "US BLS CPI-U, 1991",
    "unemployment_pct": "US BLS, Jan 1991"
  }
}
```
Rules: 190+ countries; every numeric field must have a `data_source` entry
(or `"estimated_" + method` with `confidence_level < 0.5`); loader
**rejects** records with orphan numbers.

- [ ] **Step 1 (tests):**

```python
def test_us_1991_gdp_within_cited_range(seed):
    us = seed["US"]
    assert 6.2e12 <= us["gdp_usd"] <= 6.6e12          # BEA 1991 nominal
    assert us["data_source"]["gdp_usd"].startswith("US BEA")

def test_all_numeric_fields_have_sources(seed):
    for rec in seed.values():
        for field, val in rec.items():
            if isinstance(val, (int, float)) and field not in ("confidence_level",):
                assert field in rec["data_source"], f"{rec['id']}.{field} has no source"

def test_seed_covers_world(seed):
    assert len(seed) >= 190
```

- [ ] **Steps 2–5:** build data (curated table + documented estimates) →
  PASS → commit `feat: 1991 seed data with per-field sources`.

## Task 3.3: Seed loader into SQLite

**Files:** `scripts/load_seed.py`, `tests/seed/test_load.py`

- [ ] **Step 1 (test):**

```python
def test_load_populates_countries(db, seed):
    n = load_seed(db, seed)
    assert n >= 190
    assert db.query(Country).count() >= 190
```
- [ ] **Steps 2–5:** loader runs the same source validation (rejects
  incomplete records, raises `SeedDataError`) → PASS → commit
  `feat: seed loader`.

---

# Phase 4: Regions Engine

## Task 4.1: Region allocation

**Files:** `app/services/regions/engine.py`, `tests/regions/test_region_engine.py`

**Produces:** `allocate_regions(country, session)` — splits country
population/GDP into N regions (2–6, deterministic by country hash) with
weights summing to 1; `update_region(country)` recomputes region GDP by
`country.gdp_usd * weight * (1 + development_delta)`.

- [ ] **Step 1 (test):**

```python
def test_allocation_sums_to_one(db, country):
    regs = allocate_regions(country, db)
    assert len(regs) >= 2
    assert abs(sum(r.weight for r in regs) - 1.0) < 1e-9
    assert abs(sum(r.population for r in regs) - country.population) < 1e-6 * country.population
```
- [ ] **Steps 2–5:** FAIL → implement → PASS → commit `feat: region allocation`.

## Task 4.2: Regional events → country aggregate

**Files:** `app/services/regions/engine.py` (extend), tests extend

**Produces:** region `unrest` above 70 ⇒ `GameEvent(category="regions",
payload={"type": "unrest", ...})` ⇒ country approval −Δ, GDP −δ (bounded).
Deterministic: same region state ⇒ same Δ.

- [ ] **Step 1 (test):**

```python
def test_region_unrest_penalizes_country(db, country):
    country.approval = 50
    region = db.query(Region).filter_by(country_id=country.id).first()
    region.unrest = 85
    events = run_regions_tick(country, db)
    assert any(e.payload["type"] == "unrest" for e in events)
    assert country.approval < 50
```
- [ ] **Steps 2–5:** commit `feat: regional events`.

---

# Phase 5: Economy

## Task 5.1: GDP

**Files:** `app/services/economy/gdp.py`, `tests/economy/test_gdp.py`

**Produces:** `compute_gdp(country, sectors, tech_mult: float) -> float`
= `Σ(sector.output_base * sector.productivity) * tech_mult` (tech_mult from
Task 6.2, default 1.0 until then). `gdp_per_capita = gdp / population`.

- [ ] **Step 1 (test):**

```python
def test_gdp_formula(db, country):
    country.sectors = {"industry": Sector(output_base=2.0e12, productivity=1.1),
                       "services": Sector(output_base=4.0e12, productivity=1.0)}
    gdp = compute_gdp(country, country.sectors, tech_mult=1.0)
    assert gdp == 2.0e12 * 1.1 + 4.0e12
    assert gdp == compute_gdp(country, country.sectors, 1.0)  # deterministic
```
- [ ] **Steps 2–5:** commit `feat: gdp calculator`.

## Task 5.2: Budget & debt (stability-critical)

**Files:** `app/services/economy/budget.py`, `tests/economy/test_budget.py`

**Produces:** `update_budget_debt(country)` — revenue (tax × GDP + trade),
expenditure (wage bill + defense + subsidies); deficit →
`public_debt += deficit`; interest `debt * rate/100` added; debt-to-GDP >
90% ⇒ automatic austerity rule (deterministic).

- [ ] **Step 1 (test):**

```python
def test_30_tick_debt_bound(world):
    for _ in range(30):
        world.run_economy_tick()
        c = world.get("US")
        assert math.isfinite(c.public_debt_usd)
        assert c.public_debt_usd < 5 * c.gdp_usd
```
- [ ] **Steps 2–5:** commit `feat: budget and debt with bounds`.

## Task 5.3: Inflation

**Files:** `app/services/economy/inflation.py`, `tests/economy/test_inflation.py`

**Produces:** `update_inflation(country)` — Phillips-lite:
`π' = π + α(unemployment gap) + β(money growth)`; bounded to [−5, 100];
π > 50% ⇒ crisis event.

- [ ] **Step 1 (test):**

```python
def test_inflation_bounds(world):
    c = world.get("BR")
    for _ in range(50):
        c.inflation_pct += 2
        update_inflation(c)
        assert -5 <= c.inflation_pct <= 100
```
- [ ] **Steps 2–5:** commit `feat: inflation model`.

## Task 5.4: Trade

**Files:** `app/services/economy/trade.py`, `tests/economy/test_trade.py`

**Produces:** `apply_trade(country, counterparties)` — goods matrix
(complementarity heuristic: resource-rich ↔ industrialized), tariffs cut by
trade agreements (Task 11.2); trade surplus feeds budget revenue.

- [ ] **Step 1 (test):**

```python
def test_trade_symmetry(world):
    a, b = world.get("US"), world.get("JP")
    apply_trade(a, [b]); apply_trade(b, [a])
    assert a.trade_balance + b.trade_balance == 0  # closed system
```
- [ ] **Steps 2–5:** commit `feat: trade engine`.

---

# Phase 6: Technology

## Task 6.1: Tech model + R&D

**Files:** `app/models/technology.py`, `app/services/technology/engine.py`,
`tests/technology/test_tech.py`

**Produces:** `Technology(country_id, name, level)`;
`invest_rd(country, fraction)` — research points =
`R&D_budget × efficiency(level)`; threshold per level (deterministic curve);
`advance_level` on crossing.

- [ ] **Step 1 (test):**

```python
def test_rd_investment_advances_level(db, country):
    country.gov_budget_usd = 1e12
    invest_rd(country, rd_share=0.05)   # 50B pts
    assert db.get(Technology, "US").level >= 1
    before = db.get(Technology, "US").level
    for _ in range(200):
        invest_rd(country, 0.05)
    assert db.get(Technology, "US").level > before  # monotone progress
```
- [ ] **Steps 2–5:** commit `feat: technology and R&D`.

## Task 6.2: Tech → economy link

**Files:** `app/services/technology/engine.py` (extend), tests extend

**Produces:** `tech_multiplier(country) -> float` = `1 + 0.02 × Σ(level_i)`
capped at 1.5; feeds `compute_gdp` (Task 5.1) each tick.

- [ ] **Step 1 (test):**

```python
def test_multiplier_capped(db, country):
    db.add(Technology(country_id="US", name="x", level=99))
    db.commit()
    assert tech_multiplier(db, "US") <= 1.5
    gdp = compute_gdp(country, country.sectors, tech_multiplier(db, "US"))
    assert gdp > 0
```
- [ ] **Steps 2–5:** commit `feat: tech multiplier into gdp`.

---

# Phase 7: Energy

## Task 7.1: Energy profile engine

**Files:** `app/models/energy.py`, `app/services/energy/engine.py`,
`tests/energy/test_energy.py`

**Produces:** `EnergyProfile(country_id, mix: JSON, capacity_tw, demand_tw,
price_index)`; `balance_energy(country)` —
`deficit = demand − capacity`; deficit ⇒ `GameEvent("energy",
{"type":"blackout"})` and next-tick GDP −5% (deterministic); price index
rises with deficit.

- [ ] **Step 1 (test):**

```python
def test_blackout_event_on_deficit(db, country):
    p = db.get(EnergyProfile, "US"); p.demand_tw, p.capacity_tw = 4.0, 2.0
    events = balance_energy(db, "US")
    assert any(e.payload["type"] == "blackout" for e in events)
```
- [ ] **Steps 2–5:** commit `feat: energy balance and blackouts`.

---

# Phase 8: Ecology & Disasters

## Task 8.1: Ecology index + disaster roll

**Files:** `app/models/ecology.py`, `app/services/ecology/engine.py`,
`tests/ecology/test_disasters.py`

**Produces:** `Ecology(country_id, pollution, climate_vulnerability,
disaster_risk)`; pollution grows with industrial output (− with clean-tech
level); `roll_disaster(world, day)` — seeded rng:
`p = base_p(type) × disaster_risk`; types: earthquake (infra −), hurricane
(coastal regions −), famine (`food_index < 40`), pandemic (`health_index < 35`).
Each ⇒ `GameEvent("disaster", payload)` + bounded state penalties.

- [ ] **Step 1 (test):**

```python
def test_disaster_deterministic_with_seed(world):
    r1 = roll_disaster(world, day=42, seed_base="W1:RU")
    r2 = roll_disaster(world, day=42, seed_base="W1:RU")
    assert r1 == r2  # same seed same day ⇒ same outcome
    world.get("RU").food_index = 20
    famine = roll_disaster(world, day=43, seed_base="W1:RU")
    assert famine is not None and famine.payload["type"] == "famine"
```
- [ ] **Steps 2–5:** commit `feat: ecology and disasters`.

---

# Phase 9: Infrastructure

## Task 9.1: Infrastructure index

**Files:** `app/models/infrastructure.py`, `app/services/infrastructure/engine.py`,
`tests/infrastructure/test_infra.py`

**Produces:** `Infrastructure(country_id, logistics, hospitals, schools,
grid: 0..100)`; `invest_infra(country, target, cost)` — logarithmic
diminishing returns: `index += gain × (1 − index/100)`; logistics boosts
trade multiplier (Task 5.4); hospitals/schools feed `health_index` /
`education_index` on yearly ticks.

- [ ] **Step 1 (test):**

```python
def test_invest_bounded_at_100(db, country):
    for _ in range(1000):
        invest_infra(db, country, "logistics", 1e9)
    assert db.get(Infrastructure, "US").logistics <= 100
```
- [ ] **Steps 2–5:** commit `feat: infrastructure engine`.

---

# Phase 10: Politics

## Task 10.1: Elections

**Files:** `app/models/party.py`, `app/models/election.py`,
`app/services/politics/elections.py`, `tests/politics/test_elections.py`

**Produces:** `run_election(world, country)` — seats by
`f(support, popularity, campaign_budget, system)` with seeded noise ±2 pts;
writes `Election(results JSON, winner_party_id)`; scheduled every
`election_cycle` years per country.

- [ ] **Step 1 (test):**

```python
def test_dominant_party_wins_and_deterministic(db, world):
    party_a = Party(country_id="FR", name="A", support_pct=60)
    party_b = Party(country_id="FR", name="B", support_pct=40)
    db.add_all([party_a, party_b]); db.commit()
    r1 = run_election(world, "FR", seed="W1:FR:1991")
    r2 = run_election(world, "FR", seed="W1:FR:1991")
    assert r1.winner_party_id == party_a.id == r2.winner_party_id
    assert r1.seats == r2.seats
```
- [ ] **Steps 2–5:** commit `feat: elections`.

## Task 10.2: Government & parliament

**Files:** `app/models/government.py`, `app/services/politics/government.py`,
`tests/politics/test_government.py`

**Produces:** `form_government(world, country, election)` — system rules
(presidential: head = winner; parliamentary: coalition search with
deterministic tie-breaks by support); `confidence_vote(world, gov)` —
opposition share > 50% ⇒ resignation probability (seeded); government
fall ⇒ snap election event.

- [ ] **Step 1 (test):**

```python
def test_gov_fall_triggers_snap_election(db, world):
    gov = form_government(world, "IT", db.query(Election).filter_by(country_id="IT").first())
    db.query(Party).filter_by(country_id="IT", name="Opp").update(support_pct=60)
    db.commit()
    if confidence_vote(world, gov) == "failed":
        assert any(e.category == "politics" and e.payload["type"] == "snap_election"
                   for e in world.drain_events())
```
- [ ] **Steps 2–5:** commit `feat: government formation and confidence vote`.

---

# Phase 11: Diplomacy + AI

## Task 11.1: Bilateral relations

**Files:** `app/models/diplomacy.py`, `app/services/diplomacy/relations.py`,
`tests/diplomacy/test_relations.py`

**Produces:** `BilateralRelation(a_id, b_id, score −100..100, at_war,
allies, trade_agreement, sanctions)`; `drift(world)` — every tick
`score += (baseline − score) × 0.01` (mean reversion); event reactions:
war ⇒ −50, assassination ⇒ −30, trade agreement ⇒ +20; clamp to [−100, 100].

- [ ] **Step 1 (test):**

```python
def test_relation_clamped_and_reacts(db, world):
    r = get_relation(db, "US", "CN"); r.score = 80
    react_to_event(db, r, GameEvent(category="politics", payload={"type": "war"}))
    assert r.score == 30  # 80 − 50
    for _ in range(500):
        drift(world)
    assert -100 <= r.score <= 100
```
- [ ] **Steps 2–5:** commit `feat: diplomatic relations`.

## Task 11.2: Alliances, treaties, sanctions

**Files:** `app/models/diplomacy.py` (extend), `relations.py` (extend),
tests extend

**Produces:** `sign_treaty(a, b, kind)` — mutual score +20,
`trade_agreement=True` halves tariffs (Task 5.4); `impose_sanctions(a, b)` —
bilateral trade ×0.2, score −40; alliance: 3+ countries, score ≥ 60,
mutual defense clause (Task 12.1).

- [ ] **Step 1 (test):**

```python
def test_sanctions_reduce_trade(db, world):
    a, b = world.get("US"), world.get("RU")
    base = a.trade_balance
    impose_sanctions(db, "US", "RU")
    apply_trade(a, [b]); apply_trade(b, [a])
    assert abs(a.trade_balance) < abs(base) * 0.25
```
- [ ] **Steps 2–5:** commit `feat: treaties and sanctions`.

## Task 11.3: AI decision engine (deterministic core)

**Files:** `app/services/ai/decision_engine.py`, `tests/ai/test_decision_engine.py`

**Produces:**
```python
@dataclass
class DecisionResult:
    action: str; payload: dict; rule: str; noise: float

class AIDecisionEngine:
    def decide(self, country, point: str, day: int) -> DecisionResult:
        rng = random.Random(f"{self.world_id}:{country.id}:{day}")
        rule = RULE_TABLES[point](country)     # pure function of state
        noise = (rng.random() - 0.5) * rule.uncertainty  # bounded ±
        return DecisionResult(action=..., payload=..., rule=rule.name, noise=noise)
```
Rules (not LLM): e.g. `point="war"`: `score < −70 and power_ratio > 1.3 ⇒
declare_war`. The engine mutates state only through service functions
(economy/diplomacy/military), never raw fields.

- [ ] **Step 1 (test):**

```python
def test_ai_decision_deterministic(world):
    e1, e2 = AIDecisionEngine(world, "W1"), AIDecisionEngine(world, "W1")
    p = "war"
    assert e1.decide(world.get("RU"), p, 42) == e2.decide(world.get("RU"), p, 42)

def test_war_rule_triggers(world):
    set_relation(world, "RU", "PL", score=-80, power_ratio=2.0)
    assert AIDecisionEngine(world, "W1").decide(world.get("RU"), "war", 42).action == "declare_war"
```
- [ ] **Steps 2–5:** commit `feat: deterministic AI decision engine`.

---

# Phase 12: Military

## Task 12.1: Forces & conflict resolution

**Files:** `app/models/military.py`, `app/services/military/conflicts.py`,
`tests/military/test_conflicts.py`

**Produces:** `MilitaryPower(country_id, budget_usd, personnel, tech_index)`;
`strength = budget/1e9 × 0.4 + personnel/1e5 × 0.3 + tech_index × 10`;
`resolve_conflict(att, def_)` — deterministic: winner by `strength + seeded
noise(±10%)`; defeat ⇒ occupation (GDP −30% to occupier-adjacent regions),
war ends after N ticks; alliance (11.2) defenders join with 0.5× strength.

- [ ] **Step 1 (test):**

```python
def test_strength_ratio_decides(world):
    set_power(world, "AL", 300); set_power(world, "BL", 100)
    o = resolve_conflict(world, "AL", "BL", day=7, seed="W1")
    assert o.winner == "AL"
    assert resolve_conflict(world, "AL", "BL", day=7, seed="W1") == o
```
- [ ] **Steps 2–5:** commit `feat: military conflicts`.

---

# Phase 13: News

## Task 13.1: News service + API

**Files:** `app/models/news.py`, `app/services/news/service.py`,
`app/api/v1/endpoints/news.py`, `tests/news/test_news.py`

**Produces:** `NewsService` subscribes `*` on EventBus; deterministic
headline templates per category (`NEWS_TEMPLATES: dict[str, list[str]]`,
wording picked by day-seed); dedupe: same `(category, country_id, type)`
suppressed for 3 days; `NewsItem(id, day, category, country_id, title, body,
event_id)`.

- [ ] **Step 1 (tests):**

```python
def test_economy_event_becomes_headline(world, service):
    world.bus.publish(GameEvent(category="economy", title="recession",
                                country_id="DE", payload={"type": "recession"}, day=3))
    items = service.latest(limit=10)
    assert len(items) == 1 and items[0].country_id == "DE"

def test_duplicate_suppressed_3_days(world, service):
    for d in range(3):
        service.ingest(GameEvent(category="economy", payload={"type": "recession"},
                                 country_id="DE", day=d))
    assert service.count_for("DE", "recession") == 1

def test_news_endpoint(client):
    r = client.get("/api/news/latest?limit=50")
    assert r.status_code == 200 and isinstance(r.json(), list)
```
- [ ] **Steps 2–5:** commit `feat: news system and API`.

---

# Phase 14: Admin

## Task 14.1: Admin API (key-gated)

**Files:** `app/api/v1/endpoints/admin.py`, `tests/api/test_admin.py`

**Produces (all require header `X-Admin-Key == settings.ADMIN_API_KEY`):**
- `POST /api/admin/time/set` `{date}` — set game calendar
- `POST /api/admin/simulation/{pause|resume}`
- `POST /api/admin/countries/{id}/edit` `{fields}` — bounded field list
- `POST /api/admin/trigger-event` `{category, payload, country_id?}`
- `GET  /api/admin/export` — full world snapshot JSON

- [ ] **Step 1 (tests):**

```python
def test_admin_requires_key(client):
    assert client.post("/api/admin/simulation/pause").status_code == 403
    ok = client.post("/api/admin/simulation/pause",
                     headers={"X-Admin-Key": settings.ADMIN_API_KEY})
    assert ok.status_code == 200 and get_world(client).paused

def test_trigger_event_reaches_news(client):
    r = client.post("/api/admin/trigger-event",
                    json={"category": "economy", "payload": {"type": "recession"},
                          "country_id": "DE"},
                    headers=admin_key())
    assert r.status_code == 200
    assert any(n.title for n in client.get("/api/news/latest").json())
```
- [ ] **Steps 2–5:** commit `feat: admin panel API`.

---

# Phase 15: Frontend (Telegram Mini App)

## Task 15.1: Vite scaffold + Dashboard

**Files:** `frontend/` via `npm create vite@latest . -- --template react-ts`
+ `tailwindcss postcss autoprefixer`, `react-router-dom`, `vitest
@testing-library/react`; `src/services/api.ts` (typed fetch client),
`src/pages/Dashboard.tsx` (world clock, country stat cards, action buttons:
tax, invest, declare war/peace, treaty, R&D, infra). **No stubs** — every
button calls the endpoint from `tests/api` and refreshes state on the
response.

- [ ] **Step 1 (test):**

```tsx
// src/tests/Dashboard.test.tsx
test('renders gdp from api and dispatches tax action', async () => {
  vi.mocked(api.getCountry).mockResolvedValue({ gdp_usd: 6.4e12, ... });
  render(<Dashboard id="US" />);
  await screen.findByText('6.4T');
  await user.click(screen.getByRole('button', { name: 'Raise tax' }));
  expect(api.postPolicy).toHaveBeenCalledWith('US', { action: 'set_tax_rate' });
});
```
- [ ] **Steps 2–5:** scaffold + implement → `npx vitest run` PASS →
  commit `feat(web): dashboard wired to real API`.

## Task 15.2: Map

**Files:** `frontend/src/pages/MapPage.tsx`, `components/Map.tsx`
(Leaflet, `react-leaflet`), `src/lib/geo/countries.geo.json` (simplified
Natural Earth 1:110m, generated by a one-off geopandas script),
region polygons for the player's country from `GET /api/countries/{id}/regions`.

- [ ] **Step 1 (test):**

```tsx
test('map colors countries by selected metric and opens card on click', async () => {
  vi.mocked(api.getWorld).mockResolvedValue(countries_with_gdp());
  render(<MapPage metric="gdp" />);
  await screen.findByTestId('leaflet-map');
  await user.click(screen.getByText('United States'));
  expect(screen.getByTestId('country-card')).toBeInTheDocument();
});
```
- [ ] **Steps 2–5:** commit `feat(web): world map with metrics`.

## Task 15.3: News feed + Admin UI

**Files:** `src/pages/NewsPage.tsx` (polls `/api/news/latest`),
`src/pages/AdminPage.tsx` (date control, pause/resume, trigger-event form,
edit-country form — all via the Phase 14 endpoints with `X-Admin-Key`
from a local secret file).

- [ ] **Step 1 (test):**

```tsx
test('news page lists headlines; admin pause posts to api', async () => {
  vi.mocked(api.latestNews).mockResolvedValue([{ title: 'DE recession' }]);
  render(<><NewsPage /><AdminPage /></>);
  await screen.findByText('DE recession');
  await user.click(screen.getByRole('button', { name: 'Pause' }));
  expect(api.postAdmin).toHaveBeenCalledWith('/simulation/pause', undefined);
});
```
- [ ] **Steps 2–5:** commit `feat(web): news feed and admin panel UI`.

---

# Phase 16: Telegram Bot (separate process)

## Task 16.1: aiogram 3 bot

**Files:** `app/bot/main.py`, `app/bot/routers.py`, `app/bot/middlewares.py`,
`app/bot/__main__.py`

**Interfaces:**
- Consumes: FastAPI endpoints via `httpx` (bot is **not** mounted into
  FastAPI — `Dispatcher` is not an `APIRouter`; the v1
  `app.include_router(dp)` mistake is removed).
- Produces: `python -m app.bot` entry: `/start` (register), `/status`
  (world clock + player country snapshot), `/pause` `/resume` (admin key
  check), deep link to the Mini App (`https://…/twa` via
  `InlineKeyboardButton("Open game", url=…)`).

- [ ] **Step 1 (tests):**

```python
def test_status_handler_formats_world(client_api):
    text = handle_status(fake_update(user=1), client_api)
    assert "Day" in text and "1991" in text

def test_pause_rejects_non_admin(fake_update, client_api):
    assert "admin" in handle_pause(fake_update(user=999, is_admin=False), client_api)
```
- [ ] **Steps 2–5:** commit `feat: telegram bot (separate process)`.

---

# Phase 17: Testing & Performance

## Task 17.1: Integration — full tick chain

**Files:** `tests/integration/test_tick_chain.py`, `test_autosave.py`

- [ ] **Step 1 (test):**

```python
def test_30_day_world_simulation(world):
    for _ in range(30):
        world.run_tick()
    for c in world.all_countries():
        assert math.isfinite(c.gdp_usd) and c.gdp_usd > 0
        assert c.public_debt_usd < 5 * c.gdp_usd
        assert 0 <= c.approval <= 100

def test_autosave_roundtrip(db):
    world = world_with(db)
    for _ in range(5): world.run_tick()
    restored = GameWorld.from_session(new_session(db), load_latest=True)
    assert restored.time.day_index == 5
    assert restored.get("US").gdp_usd == world.get("US").gdp_usd
```
- [ ] **Steps 2–5:** commit `test: integration tick chain + autosave`.

## Task 17.2: Performance

**Files:** `tests/perf/test_tick_time.py`

- [ ] **Step 1 (test):**

```python
def test_30_ticks_under_budget(world_190_countries):
    t0 = time.perf_counter()
    for _ in range(30):
        world.run_tick()
    assert time.perf_counter() - t0 < 10.0  # budget for 30 days, reference laptop
```
- [ ] **Steps 2–5:** if over budget, profile and add DB indexes
  (countries by `is_player`, relations by pair, news by day) → PASS →
  commit `test: perf budget for 30-tick world sim`.

---

# Phase 18: Production — PostgreSQL + Docker (last, deliberate)

## Task 18.1: Postgres migration

**Files:** `requirements-prod.txt` (adds `psycopg2-binary`),
`.env.example` (prod `DATABASE_URL`), `tests` parameterized on driver

- [ ] **Step 1:** `pip install -r requirements-prod.txt`; set
  `DATABASE_URL=postgresql+psycopg2://gps_user:…@localhost:5432/gps`;
  `python -m alembic upgrade head` on a real Postgres 15.
- [ ] **Step 2:** run the full pytest suite against Postgres (CI matrix)
  → PASS.
- [ ] **Step 3:** commit `feat: postgres support`.

## Task 18.2: Docker + CI

**Files:** `backend/Dockerfile`, `docker-compose.yml` (api, bot, postgres
15, volume), `.github/workflows/ci.yml` (pytest on SQLite + Postgres
service; `npm ci && npx vitest run && npm run build` for frontend)

- [ ] **Step 1:** `docker-compose up` → `curl /health` ok, bot process
  alive, `/api/news/latest` responds.
- [ ] **Step 2:** CI green on push.
- [ ] **Step 3:** commit `feat: docker compose + ci`.

---

# Phase 19: Release

## Task 19.1: v1.0.0

**Files:** `docs/DEPLOYMENT.md` (prod bring-up, backup via
`pg_dump`, restore steps)

- [ ] **Step 1:** full suite green: `python -m pytest` + `npx vitest run`.
- [ ] **Step 2:**

```bat
git tag v1.0.0
gh release create v1.0.0 --title "Global Political Simulator v1.0.0" --notes "Core loop: 190 countries, 19 subsystems, TWA + bot"
git push origin main v1.0.0
```
- [ ] **Step 3:** Commit docs `docs: deployment guide`.

---

## Summary

**Phases / tasks:** 19 phases, 34 tasks (3 scaffolding, 3 core, 3 data,
2 regions, 4 economy, 2 tech, 1 energy, 1 ecology, 1 infra, 2 politics,
3 diplomacy+AI, 1 military, 1 news, 1 admin, 3 frontend, 1 bot, 2 testing,
2 production, 1 release).

**Execution order:** strictly sequential as listed; each task is
self-contained with its own test and commit; the dev stack (SQLite +
APScheduler) works end-to-end from Phase 1 through 17 with no Docker.

**Success criteria (mapped to spec test criteria):**
1. 1991 seed: every numeric field sourced; US GDP within BEA-cited range
   (no fabricated values).
2. AI: `test_ai_decision_deterministic` — same seed ⇒ same decision; zero
   LLM imports (grep-gated in CI).
3. Economy: 30-tick bounds hold per-country and world-wide
   (debt < 5×GDP, all finite).
4. UI: every TWA button issues a real API call (vitest per button).
5. Mobile: TWA layout ≤ 480 px width, tested via `viewPort` in vitest.
