"""GameWorld — aggregate root. One tick = one game day.

Engine order per tick (per plan Phase 2.3):
regions -> economy -> technology -> energy -> infrastructure ->
ecology/disasters -> politics -> diplomacy+AI -> military -> news.

``run_tick`` advances the clock and chains the sub-engines in that
order, then publishes the "tick" system event and autosaves a
``WorldSnapshot``. Sub-engine ticks are also callable individually
(tests call them directly).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from app.simulation.clock import GameTime
from app.simulation.events.event import GameEvent
from app.simulation.events.event_bus import EventBus
from app.services.ecology.engine import update_pollution, roll_disaster


@dataclass
class TickReport:
    day: int
    events: list = field(default_factory=list)


# Country columns persisted in autosave payloads. ``sectors`` is a plain
# (non-column) dict on the model, so it is serialized separately below.
_SNAPSHOT_FIELDS = (
    "id", "name", "iso_a3", "population", "gdp_usd", "gdp_per_capita_usd",
    "gov_budget_usd", "public_debt_usd", "inflation_pct",
    "unemployment_pct", "political_system", "currency_code", "capital",
    "food_index", "health_index", "education_index", "corruption_index",
    "approval", "tax_rate_pct", "rd_share", "confidence_level",
    "is_player",
)
_SNAPSHOT_JSON_FIELDS = ("data_source",)

# A battle at most once per pair per week of game time: without the
# throttle, a −30% GDP loss would land every tick and collapse warring
# economies (also keeps the chain test's bounds intact).
WAR_RESOLUTION_COOLDOWN_DAYS = 7


class GameWorld:
    def __init__(self, session, time: GameTime, bus: EventBus):
        self.session = session
        self.time = time
        self.bus = bus
        self._events: list[GameEvent] = []
        self.paused: bool = False
        # News is null until subscribed; from_session wires it so the
        # chain's events actually reach the news feed.
        self.news_service = None

    @classmethod
    def from_session(cls, session, start_date: Optional[date] = None,
                     load_latest: bool = False):
        """Build the world; with ``load_latest`` restore the newest
        autosave (clock + country state + sector productivity).

        The snapshot stores the start date so the restored clock is
        bit-identical (custom start dates survive a restart).
        """
        from app.models.snapshot import WorldSnapshot

        snap = None
        if load_latest:
            snap = (session.query(WorldSnapshot)
                    .order_by(WorldSnapshot.day.desc()).first())
        if snap is None:
            if start_date is None:
                start_date = date(1991, 1, 1)
            world = cls(session, GameTime(start_date=start_date), EventBus())
        else:
            payload = snap.payload or {}
            start = date.fromisoformat(payload["start_date"]) \
                if payload.get("start_date") else date(1991, 1, 1)
            world = cls(session, GameTime(start_date=start), EventBus())
            world.time.advance_days(snap.day)
            world._restore_countries(payload.get("countries", []))

        # News delivery happens through the bus subscription.
        from app.services.news.service import NewsService
        world.news_service = NewsService(session, world.bus)
        return world

    def drain_events(self) -> list[GameEvent]:
        out = list(self._events)
        self._events = []
        return out

    def run_tick(self) -> TickReport:
        if self.paused:
            return TickReport(day=self.time.day_index, events=[])
        self.time.advance_days(1)
        # Engine chain (plan Phase 2.3): regions -> economy -> technology ->
        # energy -> infrastructure -> ecology/disasters -> politics ->
        # diplomacy+AI -> military -> news.
        self.run_regions_tick()
        self.run_economy_tick()
        self.run_technology_tick()
        self.run_energy_tick()
        self.run_infrastructure_tick()
        self.run_ecology_tick()
        self.run_politics_tick()
        self.run_diplomacy_tick()
        self.run_military_tick()
        # News delivery: NewsService subscribed to the bus ingests
        # events during publish() above and persists headlines.
        ev = GameEvent(category="system", title="tick", day=self.time.day_index)
        self.bus.publish(ev)
        self._events.append(ev)
        self._autosave()
        return TickReport(day=self.time.day_index, events=list(self._events))

    def _init_transient_country(self, c):
        """Populate the plain (non-column) Country attributes.

        SQLAlchemy skips ``Country.__init__`` for rows loaded from the
        DB, so ``sectors``/``trade_*`` would be missing (the trade
        engine reads them every tick).
        """
        if c is None:
            return c
        plain = getattr(c, "__dict__", {})
        if "sectors" not in plain:
            c.sectors = {}
        if "trade_balance" not in plain:
            c.trade_balance = 0.0
        if "trade_revenue" not in plain:
            c.trade_revenue = 0.0
        return c

    def get(self, country_id: str):
        from app.models.country import Country
        return self._init_transient_country(
            self.session.get(Country, country_id))

    def all_countries(self):
        from app.models.country import Country
        return [self._init_transient_country(c)
                for c in self.session.query(Country).all()]

    # -- autosave ---------------------------------------------------------

    def _country_payload(self, c) -> dict:
        data = {f: getattr(c, f) for f in _SNAPSHOT_FIELDS}
        for f in _SNAPSHOT_JSON_FIELDS:
            data[f] = getattr(c, f) or {}
        sectors = getattr(c, "sectors", None) or {}
        data["sectors"] = {
            name: {"output_base": s.output_base, "productivity": s.productivity}
            for name, s in sectors.items()
        }
        return data

    def _restore_countries(self, rows: list) -> None:
        from app.models.country import Country
        from app.services.economy.gdp import Sector

        for row in rows:
            c = self.session.get(Country, row["id"])
            if c is None:
                continue
            for f in _SNAPSHOT_FIELDS:
                if f != "id" and f in row:
                    setattr(c, f, row[f])
            for f in _SNAPSHOT_JSON_FIELDS:
                if f in row:
                    setattr(c, f, row[f])
            sectors = row.get("sectors") or {}
            c.sectors = {
                name: Sector(output_base=s["output_base"],
                             productivity=s["productivity"])
                for name, s in sectors.items()
            }
        self.session.commit()

    def _autosave(self) -> None:
        """One snapshot row per tick day (enables hot restart)."""
        from app.models.snapshot import WorldSnapshot

        row = WorldSnapshot(
            day=self.time.day_index,
            date=self.time.current_date,
            payload={
                "start_date": self.time.start_date.isoformat(),
                "countries": [self._country_payload(c)
                              for c in self.all_countries()],
            },
        )
        self.session.merge(row)
        self.session.commit()

    # -- sub-engine ticks -------------------------------------------------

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
        # scaled by its logistics quality (infrastructure engine). The
        # session is passed so treaty tariffs and sanctions apply.
        for c in countries:
            others = [by_id[o] for o in by_id if o != c.id]
            apply_trade(c, others, day=day,
                        logistics_mult=trade_multiplier(self.session, c.id),
                        session=self.session)

        # 3) budget & debt
        for c in countries:
            update_budget_debt(c)

        # 4) inflation
        for c in countries:
            for ev in update_inflation(c, day=day):
                self._events.append(ev)

        self.session.commit()

    def run_energy_tick(self) -> None:
        """Energy balance per country (deficit → blackout event +
        price index up; surplus → price recovery)."""
        from app.services.energy.engine import balance_energy

        day = self.time.day_index
        for c in self.all_countries():
            for ev in balance_energy(self.session, c.id):
                ev.day = day
                self.bus.publish(ev)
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

    def run_regions_tick(self) -> None:
        """Check all regions for unrest; emit events and apply
        country-level penalties."""
        from app.services.regions.engine import run_regions_tick

        day = self.time.day_index
        for c in self.all_countries():
            events = run_regions_tick(c, self.session, day=day)
            for ev in events:
                self.bus.publish(ev)
                self._events.append(ev)
        self.session.commit()

    def run_technology_tick(self) -> None:
        """No per-tick action needed; tech_multiplier is read during
        economy tick's GDP computation, and invest_rd is called inside
        run_economy_tick. This placeholder preserves engine order."""
        pass

    def run_military_tick(self) -> None:
        """Resolve one battle per at-war pair, at most once per
        ``WAR_RESOLUTION_COOLDOWN_DAYS`` per pair (deterministic seed).

        Pairs iterate in canonical (a<b) order; the *first* aggressor
        keeps ``resolve_conflict(world, att, def_)`` semantics.
        """
        from app.models.diplomacy import BilateralRelation
        from app.services.military.conflicts import resolve_conflict

        day = self.time.day_index
        at_war = (self.session.query(BilateralRelation)
                  .filter(BilateralRelation.at_war.is_(True)).all())
        for rel in at_war:
            if (rel.resolved_day or 0) > day - WAR_RESOLUTION_COOLDOWN_DAYS:
                continue
            # Re-check day-by-day: a pair declared earlier this tick is
            # resolved here; the cooldown guards 7 days thereafter.
            att, def_ = rel.a_id, rel.b_id
            outcome = resolve_conflict(self, att, def_, day=day, seed="W1")
            rel.resolved_day = day
            ev = GameEvent(
                category="military",
                title=f"Battle {'won' if outcome.winner == att else 'lost'} by {att}",
                description=(f"{att} vs {def_}: {outcome.winner} prevails "
                             f"(day {day})."),
                day=day, country_id=att,
                payload={"type": "battle", "attacker_id": att,
                         "defender_id": def_, "winner_id": outcome.winner},
            )
            self.bus.publish(ev)
            self._events.append(ev)

        self.session.commit()
