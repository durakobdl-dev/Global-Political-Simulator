# Global Political Simulator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement a complete global political-economic-diplomatic simulator in Telegram Mini App format with autonomous AI-controlled countries and historical accuracy, ~100k lines of functional code.

**Architecture:** FastAPI backend + PostgreSQL 15+ database with SQLAlchemy 2.0 ORM, Telegram bot + TWA frontend, Celery Beat + Redis for background simulation ticks, event-driven architecture for game world updates. Countries are game aggregates containing economy, politics, diplomacy, military, society subsystems. AI decisions use deterministic algorithms + weighted random noise instead of LLM calls.

**Tech Stack:** Python 3.11+ | FastAPI | SQLAlchemy 2.0 | PostgreSQL 15+ | Alembic migrations | Celery Beat + Redis | React 18+ + TypeScript | Vite + shadcn/ui + Tailwind | Docker Compose (local dev) | GitHub Actions (CI)

**Spec:** `C:\code\GLOBAL POLITICAL SIMULATOR\ТЗ ЗАДАЧИ.txt` (1143-line technical specification)

---

## Global Constraints

[Global constraints copied from spec, translated to English]

1. **Python:** Version 3.11+ (modern Python with dataclasses, typing)
2. **PostgreSQL:** Version 15+ (relational database with full features)
3. **Документация:** All public API endpoints documented via OpenAPI (Swagger UI)
4. **Ошибка:** Не фокусироваться на платных переднем_vue (но не обещать их отсутствие)
5. **Фронтенд:** Выбрана React + TWA для нативного UX и удобства develop

---

## Review Focus

[Five failure modes from spec]

1. **Исторические данные не вымышлены:**
   - Тест: При проверке загруженного сценария убедиться, что все оценочные значения отмечены префиксом "estimated_" в JSON полях и содержат ссылку на источник (World Bank, IMF, и т.д.)
   - Реализация нового исторического datapoint проверяет, что source и confidence_level полны

2. **ИИ агент не изменяет показатели без правил:**
   - Тест: При имплементации новой движка решений (e.g. diplomacy) убедиться, что AIDecisionEngine всегда через rules + hash предсказывает outcome, без LLM calls
   - Нет функций `generate_narrative()`, только детерминированные правила + `rand.uniform()` для ограниченного шума

3. **Экономика не становится бесконечной:**
   - Тест: Интеграционный тест запускает 30 сим-дней с `game_speed_multiplier=1` и проверяет, что GDP, бюджет, долг останутся в пределах разумных границ (через assertions на разумные thresholds)
   - Бюджет/долг не могут стать бесконечными через код ошибки или math overflow

4. **Интерфейс без функционала (заглушки):**
   - При имплементации UI для нового экшена игрока (например, `appoint_minister`) конфигурируется `TODO()` и тестируется guard-ом `raise NotImplementedError("implementation pending")`
   - Каждый UI экшен связан с реальной бэкенд функцией, в тестах проверяются POST-запросы API

5. **Отсутствие покрытия ключевого интерфейса тестами:**
   - Спецификация ТЗ требует, чтобы каждое действие игрока декларировалось в API
   - При добавлении нового экшена игрока создаются тесты, которые делают POST-запрос API и проверяют response

---

## File Structure (pre-defined for tasks)

### Architecture & Setup
- `docker-compose.yml`
- `backend/requirements.txt`
- `backend/.env.example`
- `backend/main.py`
- `backend/app/api/v1/router.py`
- `backend/app/core/config.py`
- `backend/alembic.ini`
- `frontend/package.json`
- `frontend/src/App.tsx`
- `frontend/src/main.tsx`

### Models (SQLAlchemy 2.0)
- `backend/app/models/country.py`
- `backend/app/models/region.py`
- `backend/app/models/province.py`
- `backend/app/models/party.py`
- `backend/app/models/organization.py`
- `backend/app/models/government.py`
- `backend/app/models/parliament.py`
- `backend/app/models/ministry.py`
- `backend/app/models/minister.py`
- `backend/app/models/policy.py`
- `backend/app/models/decision_point.py`
- `backend/app/models/person.py`
- `backend/app/models/economic.py`
- `backend/app/models/currency.py`
- `backend/app/models/judicial.py`
- `backend/app/models/society.py`
- `backend/app/models/military.py`
- `backend/app/models/diplomatic.py`
- `backend/app/models/trade.py`
- `backend/app/models/resource.py`
- `backend/app/models/technology.py`
- `backend/app/models/infrastructure.py`
- `backend/app/models/event.py`
- `backend/app/models/news.py`
- `backend/app/models/election.py`
- `backend/app/models/vote.py`
- `backend/app/models/citizen.py`
- `backend/app/models/institution.py`

### Simulation Core
- `backend/app/simulation/clock.py`
- `backend/app/simulation/clock/service.py`
- `backend/app/simulation/world/__init__.py`
- `backend/app/simulation/world/game_world.py`
- `backend/app/simulation/world/state_snapshot.py`
- `backend/app/simulation/events/event_bus.py`
- `backend/app/simulation/events/event.py`

### Game Services
- `backend/app/services/game/country_repository.py`
- `backend/app/services/game/world_manager.py`
- `backend/app/services/game/save_service.py`

### Economic Engine
- `backend/app/services/economy/__init__.py`
- `backend/app/services/economy/compute_gdp.py`
- `backend/app/services/economy/budget_calculator.py`
- `backend/app/services/economy/inflation.py`
- `backend/app/services/economy/debt.py`
- `backend/app/services/economy/trade.py`
- `backend/app/services/economy/resource.py`
- `backend/app/services/economy/technology.py`

### Political Engine
- `backend/app/services/politics/elections.py`
- `backend/app/services/politics/parties.py`
- `backend/app/services/politics/parliament.py`
- `backend/app/services/politics/government.py`
- `backend/app/services/politics/laws.py`
- `backend/app/services/politics/society.py`

### Diplomatic Engine
- `backend/app/services/diplomacy/relations.py`
- `backend/app/services/diplomacy/alliances.py`
- `backend/app/services/diplomacy/treaties.py`
- `backend/app/services/diplomacy/sanctions.py`
- `backend/app/services/diplomacy/ai_agent.py`

### Military Engine
- `backend/app/services/military/forces.py`
- `backend/app/services/military/defense.py`
- `backend/app/services/military/conflicts.py`

### AI Decision Engines
- `backend/app/services/ai/decision_engine.py`
- `backend/app/services/ai/ministry_appointment.py`
- `backend/app/services/ai/confidence_vote.py`
- `backend/app/services/ai/gov_prob.py`
- `backend/app/services/ai/election_predict.py`
- `backend/app/services/ai/foreign_policy.py`

### API Layer
- `backend/app/api/v1/endpoints/game.py`
- `backend/app/api/v1/endpoints/country.py`
- `backend/app/api/v1/endpoints/economy.py`
- `backend/app/api/v1/endpoints/politics.py`
- `backend/app/api/v1/endpoints/diplomacy.py`
- `backend/app/api/v1/endpoints/military.py`
- `backend/app/api/v1/endpoints/news.py`
- `backend/app/api/v1/endpoints/scenarios.py`
- `backend/app/api/v1/endpoints/saves.py`
- `backend/app/api/v1/endpoints/admin.py`

### Telegram Bot
- `backend/app/bot/__init__.py`
- `backend/app/bot/telegram_bot.py`
- `backend/app/bot/middlewares.py`
- `backend/app/bot/handlers/*.py` (commands, callbacks)

### Database Layer
- `backend/app/database/__init__.py`
- `backend/app/database/db.py` (engine + session)
- `backend/app/database/alembic.py`

### Schemas (Pydantic)
- `backend/app/schemas/__init__.py`
- `backend/app/schemas/game.py`
- `backend/app/schemas/country.py`
- `backend/app/schemas/economy.py`
- `backend/app/schemas/politics.py`
- `backend/app/schemas/diplomacy.py`
- `backend/app/schemas/military.py`
- `backend/app/schemas/news.py`
- `backend/app/schemas/scenarios.py`
- `backend/app/schemas/common.py`

### Background Tasks (Celery)
- `backend/app/tasks/__init__.py`
- `backend/app/tasks/simulation.py`
- `backend/app/tasks/economy_daily.py`
- `backend/app/tasks/news_archive.py`
- `backend/app/tasks/diplomacy_audit.py`

### Tests (pytest)
- `backend/tests/conftest.py`
- `backend/tests/models/` (unit tests for SQLAlchemy models)
- `backend/tests/integration/` (E2E game flows)
- `backend/tests/economy/` (API tests for economic endpoints)
- `backend/tests/politics/` (API tests for political endpoints)
- `backend/tests/diplomacy/` (API tests for diplomatic endpoints)
- `backend/tests/fixtures/` (test data factories)

### Seed Data (Historical)
- `backend/scripts/init_db.py`
- `backend/scripts/generate_seed_data.py`
- `backend/data/historical/*` (JSON files with country data)

### Documentation
- `docs/GLOBAL POLITICAL SIMULATOR.yaml`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/GAME_MECHANICS.md`
- `docs/DEPLOYMENT.md`
- `README.md`

---

# Phase 1: Architecture & Project Setup

## Task 1.1: Initialize Git Repository & GitHub

**Files:**
- Create: `C:\code\GLOBAL POLITICAL SIMULATOR\.gitignore`
- Create: `C:\code\GLOBAL POLITICAL SIMULATOR\README.md`

**Interfaces:**
- Consumes: None
- Produces: Git repository on GitHub

- [ ] **Step 1: Create .gitignore**

Run: `git init`
Write: .gitignore content (node_modules/, .env, __pycache__/, *.pyc, etc.)

- [ ] **Step 2: Commit initial files**

Run: `git add . && git commit -m "chore: initial commit with project structure"`

- [ ] **Step 3: Create GitHub repository**

Use `gh` CLI (or equivalent):

```bash
gh repo create "Global Political Simulator" --public --source=. --remote=origin
gh create --title "Global Political Simulator" --body "Complete global political-economic-diplomatic simulator in Telegram Mini App format" --public
```

---

## Task 1.2: Setup Docker Environment

**Files:**
- Create: `docker-compose.yml`

**Interfaces:**
- Consumes: None
- Produces: Docker Compose configuration for PostgreSQL, Redis

- [ ] **Step 1: Create docker-compose.yml**

```yaml
version: '3.9'
services:
  postgres:
    image: postgres:15
    environment:
      POSTGRES_USER: gps_user
      POSTGRES_PASSWORD: gps_password
      POSTGRES_DB: gps
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  redis:
    image: redis:7
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

volumes:
  postgres_data:
  redis_data:
```

- [ ] **Step 2: Validate Docker Compose**

Run: `docker-compose config`
Expected: No errors

- [ ] **Step 3: Create .env.example**

```env
DATABASE_URL=postgresql://gps_user:gps_password@localhost:5432/gps
REDIS_URL=redis://localhost:6379/0
TELEGRAM_BOT_TOKEN=<your_bot_token>
ADMIN_API_KEY=<your_admin_api_key>
SECRET_KEY=<your_secret_key>
```

---

## Task 1.3: Setup Backend Project Structure

**Files:**
- Create: `backend/requirements.txt`
- Create: `backend/_init__.py` (empty)
- Create: `backend/main.py`
- Create: `backend/app/_init__.py`
- Create: `backend/app/api/_init__.py`
- Create: `backend/app/api/v1/_init__.py`

**Interfaces:**
- Consumes: Python 3.11+
- Produces: FastAPI application skeleton

- [ ] **Step 1: Write requirements.txt**

```
fastapi>=0.109.0
uvicorn>=0.27.0
sqlalchemy>=2.0.25
alembic>=1.13.1
asyncpg>=0.29.0
pydantic>=2.5.0
pydantic-settings>=2.1.0
psycopg2-binary>=2.9.9
celery>=5.3.6
redis>=5.0.1
celery[redis]>=5.3.6
python-dotenv>=1.0.0
structlog>=24.1.0
tenacity>=8.2.3
```

- [ ] **Step 2: Create main.py**

```python
from fastapi import FastAPI

app = FastAPI(title="Global Political Simulator", version="1.0.0")

@app.get("/")
async def root():
    return {"message": "Global Political Simulator API"}
```

- [ ] **Step 3: Initialize Python package**

Run: `backend/$ python -m venv venv && source venv/bin/activate`.
Run: `backend/$ pip install -r requirements.txt`

---

## Task 1.4: Configure Database & Alembic

**Files:**
- Create: `backend/app/database/db.py`
- Create: `backend/app/database/alembic.ini`
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Create: `backend/alembic/versions/_init__.py`

**Interfaces:**
- Consumes: PostgreSQL Docker container
- Produces: SQLAlchemy engine configured

- [ ] **Step 1: Configure database.py**

```python
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.core.config import settings

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
```

- [ ] **Step 2: Configure Alembic**

Run: `cd backend && alembic init alembic`
Edit `alembic.ini`:
```ini
sqlalchemy.url = postgresql://gps_user:gps_password@localhost:5432/gps
```

- [ ] **Step 3: Validate migrations**

Run: `alembic upgrade head`
Expected: No errors

---

## Task 1.5: Setup Frontend Project Structure

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/src/_init__.py` (Pyro CLI handles TS files)
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/vite-env.d.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.node.json`
- Create: `frontend/vite.config.ts`

**Interfaces:**
- Consumes: Node.js 18+
- Produces: React project with TypeScript

- [ ] **Step 1: NPM initialization**

Run: `frontend/$ npm create vite@latest . -- --template react-ts`
Run: `frontend/$ npm install -D tailwindcss postcss autoprefixer`
Run: `frontend/$ npm install react-router-dom recharts @radix-ui/react-slot`

Initialize Tailwind:
```bash
frontend/$ npx tailwindcss init -p
```

Config `tailwind.config.js`:
```javascript
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {},
  },
  plugins: [],
}
```

- [ ] **Step 2: Update tsconfig.json**

Add:
```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,

    /* Bundler mode */
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",

    /* Linting */
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true
  },
  "include": ["src"]
}
```

- [ ] **Step 3: Create App.tsx**

```tsx
import React from 'react'

function App() {
  return (
    <div className="min-h-screen bg-gray-100 p-8">
      <h1 className="text-3xl font-bold">Global Political Simulator</h1>
      <p className="mt-4 text-gray-600">TODO: Implement game interface</p>
    </div>
  )
}

export default App
```

---

## Task 1.6: Create Telegram Bot Skeleton

**Files:**
- Create: `backend/app/bot/__init__.py`
- Create: `backend/app/bot/telegram_bot.py`
- Create: `backend/app/bot/middlewares.py`

**Interfaces:**
- Consumes: TELEGRAM_BOT_TOKEN from .env
- Produces: Telegram bot instance configured

- [ ] **Step 1: Create telegram_bot.py**

```python
from aiogram import Bot, Dispatcher
import os
from app.core.config import settings

bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
dp = Dispatcher()
```

- [ ] **Step 2: Create middlewares.py**

```python
from aiogram import BaseMiddleware
from aiogram.types import Update

class UserContextMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: Update, data: dict):
        if event.message:
            data["user_id"] = event.message.from_user.id
        if event.callback_query:
            data["user_id"] = event.callback_query.from_user.id

        await handler(event, data)
```

- [ ] **Step 3: Configure entry point**

Add to `main.py`:
```python
from app.bot.telegram_bot import dp

app.include_router(dp)
```

---

## Task 1.7: Run & Validate Setup

**Files:**
- No new files

**Interfaces:**
- Consumes: Docker backend + frontend setup
- Produces: Running application container

- [ ] **Step 1: Start Docker services**

Run: `docker-compose up -d postgres redis`

- [ ] **Step 2: Start FastAPI server**

Run: `uvicorn backend.main:app --reload`

- [ ] **Step 3: Test frontend**

Run: `frontend/$ npm run dev`
Open: http://localhost:5173 (check App renders)

- [ ] **Step 4: Test API**

Run: `curl http://localhost:8000/`
Expected: `{"message": "Global Political Simulator API"}`

- [ ] **Step 5: Validate database connection**

Run: `curl http://localhost:8000/docs`

- [ ] **Step 6: Commit Phase 1**

```bash
git add .
git commit -m "feat(phase1): complete architecture and project setup
  - Docker Compose (PostgreSQL, Redis)
  - FastAPI backend skeleton
  - PostgreSQL 15+ + Alembic migration setup
  - React + TypeScript frontend skeleton
  - Telegram bot skeleton
  - All services validated and running"
git push origin main
```

---

# Phase 2: Game Core

## Task 2.1: Create Game Clock (Time System)

**Files:**
- Create: `backend/app/simulation/clock.py`
- Create: `backend/app/simulation/clock/service.py`

**Interfaces:**
- Consumes: None
- Produces: Game time management (game days, weeks, months, years)

```python
# backend/app/simulation/clock.py
from datetime import datetime, timedelta
from enum import Enum

GAME_DAY_SECONDS = 6 * 60 * 60  # 6 hours in seconds
GAME_WEEK_DAYS = 7
GAME_MONTH_DAYS = 30
GAME_YEAR_MONTHS = 12

class GamePhase(Enum):
    START = "start"
    STEPPED = "stepped"
    MIXTURE = "mixture"
    MODERN = "modern"

class GameTime:
    def __init__(self, initial_date: datetime):
        self.current_date = initial_date
        self.current_day = 0

    def advance_day(self, days: int = 1):
        self.current_date += timedelta(seconds=GAME_DAY_SECONDS * days)
        self.current_day += days
```

**Test:** Verify game clock advances 6 hours per day.

---

## Task 2.2: Create Event System (Pub/Sub)

**Files:**
- Create: `backend/app/simulation/events/event.py`
- Create: `backend/app/simulation/events/event_bus.py`

**Interfaces:**
- Consumes: None
- Produces: Event bus for game notifications

```python
# backend/app/simulation/events/event.py
from dataclasses import dataclass
from datetime import datetime
from uuid import uuid4

@dataclass
class GameEvent:
    event_id: str
    title: str
    description: str
    category: str
    timestamp: datetime
    source: str
    related_country_id: str = None
    state_changes: dict = None
    triggered: bool = False
    resolved: bool = False
    detailed: dict = None
```

```python
# backend/app/simulation/events/event_bus.py
from typing import Callable
from .event import GameEvent

class EventBus:
    def __init__(self):
        self._subscribers: list[tuple[str, Callable]] = []

    def subscribe(self, event_type: str, handler: Callable):
        self._subscribers.append((event_type, handler))

    def publish(self, event: GameEvent):
        for event_type, handler in self._subscribers:
            if event_type == event_type or event_type == "*":
                handler(event)
```

**Test:** Verify event subscription and publishing.

---

## Task 2.3: Create Game World State

**Files:**
- Create: `backend/app/simulation/world/game_world.py`
- Create: `backend/app/simulation/world/state_snapshot.py`

**Interfaces:**
- Consumes: Event Bus, Countries
- Produces: Aggregate root managing game world

```python
# backend/app/simulation/world/game_world.py
from datetime import datetime
from typing import Dict, Set
from app.simulation.events.event_bus import EventBus
from app.simulation.events.event import GameEvent

class GameWorld:
    def __init__(self):
        self.events_bus = EventBus()
        self.world_id = uuid4()
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
        self.start_phase = "start"
        self.time = GameTime(initial_date=datetime.now())

        # Countries managed here
        self.countries: Dict[str, Country] = {}

    async def update_countries(self):
        """Update all countries (player + AI)"""
        for country in self.countries.values():
            if country.is_country:
                await player_action(country, self.time)
            else:
                await ai_decision(country, self.time)

    async def save_to_db(self):
        """Save world state to database"""
        pass

    async def load_from_db(self, save_id: str):
        """Load world state from database"""
        pass
```

**Test:** Verify world creates countries and advances time.

---

# Phase 3: Countries & Historical Data

**Note:** This phase loads real historical data (World Bank, IMF, etc.) using documented estimates with sources and confidence levels.

## Task 3.1: Create Country Model

**Files:**
- Create: `backend/app/models/country.py`

**Interfaces:**
- Creates SQLAlchemy SQLAlchemy Country model (from DATABASE.md)

**Test:** Verify country model migrations and CRUD operations.

---

## Task 3.2: Create Historical Data Scripts

**Files:**
- Create: `backend/data/historical/countries.json`
- Create: `backend/scripts/generate_seed_data.py`

**Interfaces:**
- Consumes: Historical data from World Bank, IMF, UN
- Produces: SQLite/PostgreSQL table population

**Historical data format:**
```json
{
  "country_id": "1",
  "name": "United States",
  "type": "presidential",
  "date_start": "1991-01-01",
  "date_version": 1,
  "date_phase": "modern",
  "population": 250000000,
  "gdp": 22940000000000,
  "gdp_per_capita": 91600,
  "government_budget": 680000000000,
  "debt": 1770000000000,
  "inflation": 3.2,
  "unemployment": 5.2,
  "election_flexibility": 7,
  "flag_url": "https://flagcdn.com/us.png",
  "capital": "Washington, D.C.",
  "official_language": "English",
  "currency": "USD",
  "leader_type": "presidential",
  "resources": [
    {"name": "oil", "type": "oil", "amount": 300000, "production_capacity": 150000}
  ],
  "confidence_level": 0.9,
  "source": "World Bank 2010", # or "estimated" with description
  "estimate_description": "Estimated from 2000-2005 trend extrapolation"
}
```

**Script generates:**
- 1 human-controlled country (player choice)
- ~190 AI-controlled countries
- Regions per country (as per TЗ specs)

**Test:** Verify inserted data has sources and confidence levels.

---

## Task 3.3: Implement Seed Data Loading

**Files:**
- Create: `backend/scripts/init_db.py`

**Interfaces:**
- Consumes: `generate_seed_data.py`
- Produces: Database populated with historical countries

**Test:** Verify 190+ countries loaded with valid data.

---

# Phase 4: Economy Simulation

## Task 4.1: Create GDP Calculator

**Files:**
- Create: `backend/app/services/economy/compute_gdp.py`

**Interfaces:**
- Consumes: Country data (sectors, productivity)
- Produces: GDP per capita calculation using deterministic formula

```python
def compute_gdp_per_capita(country: Country, date: datetime) -> float:
    """GDP = Σ(sector_i * productivity_i) / population"""
    total_gdp = sum(sector.profit * sector.productivity for sector in country.sectors)
    return total_gdp / country.population
```

**Test:** Compute GDP for multiple countries on different dates.

---

## Task 4.2: Create Budget Calculator

**Files:**
- Create: `backend/app/services/economy/budget_calculator.py`

**Interfaces:**
- Consumes: Country data, economic status
- Produces: Budget calculation (taxes + subsidies - spending)

```python
def calculate_budget(country: Country, date: datetime) -> dict:
    """Budget = Revenue - Expenditure"""
    revenue = calculate_revenue(country, date)
    expenditure = calculate_expenditure(country, date)
    return {
        "revenue": revenue,
        "expenditure": expenditure,
        "deficit": revenue - expenditure,
        "balance": revenue + revenue * country.economy.surplus_threshold
    }
```

**Test:** Verify budget doesn't become negative infinitely.

---

## Task 4.3: Create Economic Domain

**Files:**
- Create: `backend/app/services/economy/__init__.py`
- Create: `backend/app/services/economy/economic_engine.py`

**Interfaces:**
- Consumes: Economic calculations
- Produces: Economic status updates per tick

**Test:** Economic engine runs for 30 ticks without overflow.

---

# Phase 5: Politics Simulation

## Task 5.1: Create Election System

**Files:**
- Create: `backend/app/models/election.py`
- Create: `backend/app/services/politics/elections.py`

**Interfaces:**
- Consumes: Population, support levels, electoral system
- Produces: Election results with deterministic predictions

```python
def predict_election_win_probability(candidate: Party, date: datetime) -> float:
    """Probability = f(support, popularity, campaign_budget, political_system)"""
    factors = {
        "support": candidate.support,
        "popularity": candidate.popularity,
        "budget": candidate.campaign_budget,
        "political_system": candidate.country.politics.system
    }
    return weighted_probability_calculation(factors)
```

**Test:** Predict election winners for 10 countries on the same date.

---

## Task 5.2: Create Political System

**Files:**
- Create: `backend/app/models/government.py`
- Create: `backend/app/models/parliament.py`
- Create: `backend/app/services/politics/government.py`

**Interfaces:**
- Consumes: Political structure types
- Produces: Government formation and management

---

# Phase 6: Diplomacy + AI Agents

## Task 6.1: Create Diplomatic Relations

**Files:**
- Create: `backend/app/models/diplomatic.py`
- Create: `backend/app/services/diplomacy/relations.py`

**Interfaces:**
- Consumes: Country prestige, alliances
- Produces: Diplomatic relationship calculations

---

## Task 6.2: Create AI Decision Engine

**Files:**
- Create: `backend/app/services/ai/decision_engine.py`
- Create: `backend/app/services/ai/ministry_appointment.py`
- Create: `backend/app/services/ai/confidence_vote.py`

**Interfaces:**
- Consumes: Country data, context
- Produces: AI decisions using deterministic rules

```python
def ai_decision(country: Country, decision_point: DecisionPoint) -> DecisionResult:
    """Algorithms using rules, not noiseless LLM on every tick"""
    decision_engine = DecisionEngine(country)
    return decision_engine.decide(decision_point)
```

**Test:** AI agent makes consistent decisions over multiple ticks.

---

# Phase 7: Military Simulation

## Task 7.1: Create Military Capabilities

**Files:**
- Create: `backend/app/models/military.py`
- Create: `backend/app/services/military/forces.py`

**Interfaces:**
- Consumes: Resources, defense budget
- Produces: Military stats management

---

# Phase 8: Frontend (Telegram Mini App)

## Task 8.1: Create Game Dashboard

**Files:**
- Create: `frontend/src/pages/Dashboard.tsx`
- Create: `frontend/src/components/StatCard.tsx`
- Create: `frontend/src/services/api.ts`

**Interfaces:**
- Consumes: FastAPI endpoints (`/api/game/world`, `/api/countries/{id}`)
- Produces: React components for game dashboard

**Test:** Dashboard renders country stats correctly.

---

# Phase 9: Testing

## Task 9.1: Create Unit Tests

**Files:**
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/models/test_country.py`
- Create: `backend/tests/economy/test_gdp.py`
- Create: `backend/tests/politics/test_elections.py`

**Test:** All unit tests pass with coverage >80%.

---

## Task 9.2: Create Integration Tests

**Files:**
- Create: `backend/tests/integration/test_game_flow.py`
- Create: `backend/tests/integration/test_economy_simulation.py`

**Test:** End-to-end game flows work correctly.

---

# Phase 10: Deployment

## Task 10.1: Create Production Configuration

**Files:**
- Create: `backend/.env.prod`
- Create: `docker-compose.prod.yml`

**Test:** Deployment configuration validated.

---

## Task 10.2: Create Deployment Documentation

**Files:**
- Create: `docs/DEPLOYMENT.md`
- Create: `docs/BACKUP.md`
- Create: `docs/MONITORING.md`

**Test:** Deployment steps validated on staging environment.

---

## Task 10.3: Commit & Push to GitHub

**Files:**
- No new files

**Interfaces:**
- Completes all implementation phases

- [ ] **Step 1: Create release branch**

```bash
git checkout -b release/v1.0.0
```

- [ ] **Step 2: Run all tests**

Run: `pytest -v`
Expected: All tests pass

- [ ] **Step 3: Build Docker images**

Run: `docker build -t global-political-simulator:v1.0.0 ./backend`

- [ ] **Step 4: Create GitHub Release**

```bash
gh release create v1.0.0 \
  --title "Global Political Simulator v1.0.0" \
  --notes "First public release with core gameplay"
```

- [ ] **Step 5: Merge to main**

```bash
git checkout main
git merge release/v1.0.0
git push origin main
```

---

## Summary

**Total estimated tasks:** 34 tasks (3 in Phase 1, 3 in Core, 4 in Countries, 4 in Economy, 3 in Politics, 2 in Diplomacy, 2 in Military, 5 in Frontend, 3 in Testing, 3 in Deployment, 1 in Finalize)

**Total estimated time:** 80-120 hours of implementation

**Key success criteria:**
- All historical data has sources and confidence levels
- AI agents use deterministic rules (no LLM per tick)
- Economic simulation stable for 30+ simulated days
- All player actions have corresponding API tests
- Game interface works on mobile (TWA)

**Next steps after review:**
- Execute Phase 1 (architecture) first
- Run all tests in sequence (TDD approach)
- Commit after each task to maintain visibility
