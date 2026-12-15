"""GameWorld — aggregate root. One tick = one game day.

Engine order per tick (per plan Phase 2.3):
regions -> economy -> technology -> energy -> infrastructure ->
ecology/disasters -> politics -> diplomacy+AI -> military -> news.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from app.core.config import settings
from app.database.db import SessionLocal
from app.simulation.clock import GameTime
from app.simulation.events.event import GameEvent
from app.simulation.events.event_bus import EventBus
from app.services.ecology.engine import update_pollution, roll_disaster


@dataclass
class TickReport:
    day: int
    events: list = field(default_factory=list)


class GameWorld:
    def __init__(self, session, time: GameTime, bus: EventBus):
        self.session = session
        self.time = time
        self.bus = bus
        self._events: list[GameEvent] = []
        self.paused: bool = False

    @classmethod
    def from_session(cls, session, start_date: Optional[date] = None,
                     load_latest: bool = False):
        import datetime as _dt
        if start_date is None:
            start_date = _dt.date(1991, 1, 1)
        return cls(session, GameTime(start_date=start_date), EventBus())

    def drain_events(self) -> list[GameEvent]:
        out = list(self._events)
        self._events = []
        return out

    def run_tick(self) -> TickReport:
        if self.paused:
            return TickReport(day=self.time.day_index, events=[])
        self.time.advance_days(1)
        # Engine chain — each sub-engine is plugged in by later phases.
        # Here we publish the "tick advanced" event so subscribers work.
        ev = GameEvent(category="system", title="tick", day=self.time.day_index)
        self.bus.publish(ev)
        self._events.append(ev)
        return TickReport(day=self.time.day_index, events=list(self._events))

    def get(self, country_id: str):
        from app.models.country import Country
        return self.session.get(Country, country_id)

    def all_countries(self):
        from app.models.country import Country
        return self.session.query(Country).all()

    def run_economy_tick(self) -> None:
        """Run the economy sub-engine for every country, then persist.

        Order per country: sectors→GDP, trade (symmetric across the world),
        budget/debt, inflation. Events are collected and drained via
        ``drain_events``.
        """
        from app.services.economy.gdp import compute_gdp
        from app.services.economy.budget import update_budget_debt
        from app.services.economy.inflation import update_inflation
        from app.services.economy.trade import apply_trade

        countries = self.all_countries()
        by_id = {c.id: c for c in countries}
        day = self.time.day_index

        from app.services.technology.engine import tech_multiplier, invest_rd
        from app.services.infrastructure.engine import trade_multiplier

        # 0) R&D investment advances tech levels (deterministic)
        for c in countries:
            invest_rd(c, rd_share=c.rd_share or 0.0, session=self.session)

        # 1) GDP from sectors (only when a country has sector data)
        for c in countries:
            sectors = getattr(c, "sectors", None) or {}
            if sectors:
                c.gdp_usd = compute_gdp(c, sectors, tech_mult=tech_multiplier(self.session, c.id))

        # 2) trade — symmetric flow; every country trades against the rest,
        # scaled by its logistics quality (infrastructure engine)
        for c in countries:
            others = [by_id[o] for o in by_id if o != c.id]
            apply_trade(c, others, day=day,
                        logistics_mult=trade_multiplier(self.session, c.id))

        # 3) budget & debt
        for c in countries:
            update_budget_debt(c)

        # 4) inflation
        for c in countries:
            for ev in update_inflation(c, day=day):
                self._events.append(ev)

        self.session.commit()

    def run_politics_tick(self) -> None:
        """Year-boundary elections + governments + confidence votes.

        Elections fire on days divisible by 365 (day 365, 730, ...).
        Confidence votes run every year-boundary for active governments;
        a fall schedules a snap election on the next day.
        """
        from app.services.politics.engine import (
            run_election, form_government, confidence_vote)
        from app.models.politics import Government

        day = self.time.day_index
        if day == 0 or day % 365 != 0:
            return

        for c in self.all_countries():
            election = run_election(self.session, c, day=day)
            if election is None:
                continue
            form_government(self.session, c, election)
            ev = GameEvent(category="politics", title=f"Election in {c.id}",
                           description=f"Election held in {c.name} on day {day}.",
                           day=day, country_id=c.id,
                           payload={"type": "election", "country_id": c.id,
                                    "winner_party_id": election.winner_party_id})
            self.bus.publish(ev)
            self._events.append(ev)

        # Confidence votes for every active government
        active = (self.session.query(Government)
                  .filter(Government.resigned == False)  # noqa: E712
                  .all())
        for gov in active:
            country = self.get(gov.country_id)
            if country is None:
                continue
            result = confidence_vote(self.session, country, gov)
            if result.resigned:
                ev = GameEvent(category="politics", title=f"Government falls in {country.id}",
                               description=f"{country.name} government lost confidence vote.",
                               day=day, country_id=country.id,
                               payload={"type": "government_fall", "country_id": country.id})
                self.bus.publish(ev)
                self._events.append(ev)

        self.session.commit()

    def run_infrastructure_tick(self) -> None:
        """Yearly application: hospitals feed health_index, schools feed
        education_index. No-op on non-year-boundary days."""
        from app.services.infrastructure.engine import yearly_infra_tick

        if self.time.day_index == 0 or self.time.day_index % 365 != 0:
            return
        for c in self.all_countries():
            yearly_infra_tick(self.session, c)
        self.session.commit()

    def run_ecology_tick(self) -> None:
        """Pollution growth + seeded disaster rolls for every country.

        Clean-tech level comes from the technology engine's energy domain.
        Disaster events are published to the bus and queued for draining.
        """
        from app.models.technology import Technology

        countries = self.all_countries()
        day = self.time.day_index

        for c in countries:
            clean_level = 0
            tech = (self.session.query(Technology)
                    .filter_by(country_id=c.id, name="energy").first())
            if tech is not None:
                clean_level = tech.level or 0
            update_pollution(c, self.session, clean_tech_level=clean_level)

        for c in countries:
            ev = roll_disaster(self, day=day, seed_base=f"W1:{c.id}")
            if ev is not None:
                self.bus.publish(ev)
                self._events.append(ev)

        self.session.commit()

    def run_diplomacy_tick(self) -> None:
        """Diplomacy sub-engine: per-tick mean-reversion drift plus
        rule-based AI war declarations.

        Drift runs every tick; the AI evaluates the ``"war"`` decision
        point per country and, on ``declare_war``, mutates state only
        through the diplomacy service (``declare_war``) and publishes
        a GameEvent. Engine order: diplomacy+AI after politics.
        """
        from app.services.diplomacy.relations import drift, declare_war
        from app.services.ai.decision_engine import AIDecisionEngine

        day = self.time.day_index
        drift(self.session)

        engine = AIDecisionEngine(self, "W1")
        for c in self.all_countries():
            result = engine.decide(c, "war", day)
            if result.action != "declare_war":
                continue
            target_id = result.payload.get("target")
            if not target_id:
                continue
            declare_war(self.session, c.id, target_id, day=day)
            ev = GameEvent(category="politics", title=f"War declared",
                           description=f"{c.id} declared war on {target_id} on day {day}.",
                           day=day, country_id=c.id,
                           payload={"type": "war", "country_id": c.id,
                                    "target_id": target_id})
            self.bus.publish(ev)
            self._events.append(ev)

        self.session.commit()
