# Global Political Simulator

Global geopolitical–economic–diplomatic simulator in the format of a Telegram Mini App. One human
player controls a single country; the remaining ~190 countries are governed by autonomous AI agents.

- **Historical accuracy:** starting states (1991–2020s scenarios) are built on real data from
  World Bank, IMF, UN, ILO, IEA.
- **No paid AI API calls:** every agent's decisions are made by deterministic algorithms,
  mathematical models, and weighted random noise.
- **Autosave:** game state is continuously persisted to PostgreSQL.
- **Frontend:** Telegram Mini App (React + TypeScript, mobile-first).

## Repository layout (in progress)

```
docs/                     — architecture, implementation plans, spec (ТЗ)
ТЗ ЗАДАЧИ.txt             — full technical specification
docs/GLOBAL POLITICAL SIMULATOR.yaml — architecture document
docs/superpowers/plans/   — implementation plan
backend/                  — FastAPI + Celery + PostgreSQL (Phase 1+)
frontend/                 — Telegram Mini App (Phase 8+)
.github/workflows/        — CI/CD
```

## Status

Development is in progress — see `docs/superpowers/plans/2026-12-14-global-political-simulator.md`
for the roadmap.
