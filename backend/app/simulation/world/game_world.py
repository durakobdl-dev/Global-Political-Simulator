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

# Imported lazily to avoid circular imports
from app.models.snapshot import WorldSnapshot


@dataclass
class TickReport:
    day: int
    events: list = field(default_factory=list)


# Country columns persisted in autosave payloads. ``sectors`` holds
# Sector instances in Python (SectorJSON column), so it is serialized
# separately below as plain dicts.
_SNAPSHOT_FIELDS = (
    "id", "name", "iso_a3", "population", "gdp_usd", "gdp_per_capita_usd",
    "gov_budget_usd", "public_debt_usd", "reserves_usd", "inflation_pct",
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

        # -- In-memory snapshot: one batched read at tick start --
        from app.models.diplomacy import BilateralRelation
        from app.models.country import Country

        all_rels = self.session.query(BilateralRelation).all()
        rel_map = {(r.a_id, r.b_id) if r.a_id < r.b_id else (r.b_id, r.a_id): r
                   for r in all_rels}
        # Ensure canonical (a<b) keys also exist reversed for lookups
        rel_map_rev = {(r.b_id, r.a_id) if r.a_id < r.b_id else (r.a_id, r.b_id): r
                       for r in all_rels}

        all_coun = self.session.query(Country).all()
        country_map = {c.id: self._init_transient_country(c) for c in all_coun}

        # Batched pre-load of engine side-objects; engines read them via
        # the plain attributes on the Country instance (no ORM lookups in
        # hot loops).
        from app.models.infrastructure import Infrastructure
        from app.models.region import Region
        from app.models.technology import Technology
        from app.models.energy import EnergyProfile
        from app.models.ecology import Ecology
        infra_map = {i.country_id: i for i in
                     self.session.query(Infrastructure).all()}
        region_map: dict = {}
        for rg in self.session.query(Region).all():
            region_map.setdefault(rg.country_id, []).append(rg)
        tech_map: dict = {}
        for t in self.session.query(Technology).all():
            tech_map.setdefault(t.country_id, []).append(t)
        # Countries with no Technology rows get deterministic baseline
        # domains so R&D (invest_rd) and tech_multiplier can move;
        # persists on the tick-end batch commit, so created once.
        _BASELINE_DOMAINS = ("industry", "services", "agriculture", "energy")
        for cid in country_map:
            if cid not in tech_map:
                rows = [Technology(country_id=cid, name=n, level=0,
                                    research_points=0.0)
                        for n in _BASELINE_DOMAINS]
                self.session.add_all(rows)
                tech_map[cid] = rows
        # Military power rows: lazily created from the country's GDP
        # (budget 5% of GDP, personnel GDP/250k), refreshed on each year
        # boundary so armies grow with the economy. Personnel is seed-only
        # (recruit cycle, not a daily figure).
        from app.models.military import MilitaryPower
        power_map = {p.id: p for p in self.session.query(MilitaryPower).all()}
        yearly = (self.time.day_index % 365) == 0
        new_powers: list = []
        for cid, c in country_map.items():
            gdp = c.gdp_usd or 0.0
            p = power_map.get(cid)
            if p is None:
                p = MilitaryPower(id=cid)
                p.budget_usd = 0.05 * gdp
                p.personnel = gdp / 250_000.0
                p.tech_index = 0.0
                new_powers.append(p)
                power_map[cid] = p
            elif yearly:
                p.budget_usd = 0.05 * gdp
                p.tech_index = next(
                    ((t.level or 0.0) for t in tech_map.get(cid, [])
                     if t.name == "industry"), 0.0)
        if new_powers:
            self.session.add_all(new_powers)
        energy_map = {p.country_id: p for p in
                      self.session.query(EnergyProfile).all()}
        ecology_map = {p.country_id: p for p in
                       self.session.query(Ecology).all()}
        new_profiles: list = []
        for c in country_map.values():
            c.infrastructure = infra_map.get(c.id)
            c.regions = region_map.get(c.id, [])
            c.technology_domains = tech_map.get(c.id, [])
            ep = energy_map.get(c.id)
            if ep is None:
                ep = EnergyProfile(country_id=c.id)
                new_profiles.append(ep)
            c.energy_profile = ep
            eco = ecology_map.get(c.id)
            if eco is None:
                eco = Ecology(country_id=c.id)
                new_profiles.append(eco)
            c.ecology_profile = eco
        if new_profiles:
            self.session.add_all(new_profiles)

        # ---- Engine chain (plan Phase 2.3) ----
        # All sub-engines receive rel_map / country_map instead of session
        # and work with pure dict lookups (no ORM queries inside loops).
        # Results are collected in the same dicts; batch-flushed at tick end.

        self.run_regions_tick(rel_map, country_map)
        self.run_economy_tick(rel_map, country_map)
        self.run_technology_tick(rel_map, country_map)
        self.run_energy_tick(rel_map, country_map)
        self.run_infrastructure_tick(rel_map, country_map)
        self.run_ecology_tick(rel_map, country_map)
        self.run_politics_tick(rel_map, country_map)
        self.run_diplomacy_tick(rel_map, country_map)
        self.run_military_tick(rel_map, country_map)

        # -- News: flush any headlines written during the tick ----
        # NewsService persists headlines during tick; collect and drain events.
        ev = GameEvent(category="system", title="tick", day=self.time.day_index)
        self.bus.publish(ev)
        self._events.append(ev)

        # -- Batch write: persist only changed relation/country rows ----
        # Mark dirty entries by comparing against DB snapshots; then add_all.
        # We track dirty keys by checking if any attribute changed during the tick.
        # For simplicity, mark all relations/countries that were accessed
        # (the dict-backed approach means every write is potentially a DB write).
        changed_rels = set()
        changed_coun = set()
        # Collect from sub-engine metadata if they track it; otherwise we
        # flush all relations/countries that appear in rel_map/country_map.
        # (More granular tracking can be added later if needed.)
        for key, r in rel_map.items():
            # mark as dirty — SQLite upsert is cheap, and this avoids per-query overhead
            r._dirty = True
            changed_rels.add(r)
        for cid, c in country_map.items():
            c._dirty = True
            changed_coun.add(c)

        self.session.add_all(list(changed_rels))
        self.session.add_all(list(changed_coun))
        self.session.commit()

        # -- Autosave ----
        row = WorldSnapshot(
            day=self.time.day_index,
            date=self.time.current_date,
            payload={
                "start_date": self.time.start_date.isoformat(),
                "countries": [self._country_payload(c) for c in country_map.values()],
            },
        )
        self.session.merge(row)
        self.session.commit()

        return TickReport(day=self.time.day_index, events=list(self._events))

    def _init_transient_country(self, c):
        """Populate the plain (non-column) Country attributes.

        SQLAlchemy skips ``Country.__init__`` for rows loaded from the
        DB, so the transient ``trade_*`` attrs would be missing (the trade
        engine reads them every tick). ``sectors`` is now a real column
        (SectorJSON), so it survives the load on its own.
        """
        if c is None:
            return c
        plain = getattr(c, "__dict__", {})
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

    def run_economy_tick(self, rel_map: dict, country_map: dict) -> None:
        """Run the economy sub-engine for every country, then persist.

        Uses in-memory rel_map / country_map dicts instead of session.query
        inside loops. Results are collected in the same dicts and flushed
        at tick end via batch add_all.
        """
        from app.services.economy.gdp import compute_gdp
        from app.services.economy.budget import update_budget_debt
        from app.services.economy.inflation import update_inflation
        from app.services.economy.trade import apply_trade

        countries = list(country_map.values())
        day = self.time.day_index

        from app.services.technology.engine import tech_multiplier, invest_rd
        from app.services.infrastructure.engine import trade_multiplier

        # 0) R&D investment advances tech levels (deterministic)
        for c in countries:
            invest_rd(c, rd_share=c.rd_share or 0.0, country_map=country_map)

        # 1) GDP from sectors (only when a country has sector data)
        for c in countries:
            sectors = getattr(c, "sectors", None) or {}
            if sectors:
                c.gdp_usd = compute_gdp(c, sectors, tech_mult=tech_multiplier(c.id, country_map=country_map))

        # 2) trade — symmetric flow; every country trades against the rest,
        # scaled by its logistics quality (infrastructure engine). The
        # rel_map is used for tariff/sanction lookups (single canonical-key
        # lookup inside apply_trade; counterparties stay in original order).
        for c in countries:
            infra_profile = getattr(c, "infrastructure", None)
            logistics_mult = trade_multiplier(
                c.id,
                infrastructure_map=({c.id: infra_profile}
                                    if infra_profile is not None else None))
            apply_trade(
                c,
                [o for o in countries if o is not c],
                day=day,
                logistics_mult=logistics_mult,
                rel_map=rel_map)

        # 3) budget & debt
        for c in countries:
            update_budget_debt(c)

        # 4) inflation
        for c in countries:
            for ev in update_inflation(c, day=day):
                self._events.append(ev)

    def run_energy_tick(self, rel_map: dict, country_map: dict) -> None:
        """Energy balance per country (deficit → blackout event +
        price index up; surplus → price recovery)."""
        from app.services.energy.engine import balance_energy

        day = self.time.day_index
        for c in country_map.values():
            for ev in balance_energy(self.session, c.id,
                                     profile=getattr(c, "energy_profile", None)):
                ev.day = day
                self.bus.publish(ev)
                self._events.append(ev)

    def run_politics_tick(self, rel_map: dict, country_map: dict) -> None:
        """Year-boundary elections + governments + confidence votes.

        Elections fire on days divisible by 365 (day 365, 730, ...).
        Confidence votes run every year-boundary for active governments;
        a fall schedules a snap election on the next day.
        Uses in-memory country_map instead of session.query.
        """
        from app.services.politics.engine import (
            run_election, form_government, confidence_vote)
        from app.models.politics import Government

        day = self.time.day_index
        if day == 0 or day % 365 != 0:
            return

        countries = list(country_map.values())
        for c in countries:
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
        for c in countries:
            gov = getattr(c, "government", None)
            if gov is None:
                continue
            result = confidence_vote(self.session, c, gov)
            if result.resigned:
                ev = GameEvent(category="politics", title=f"Government falls in {c.id}",
                               description=f"{c.name} government lost confidence vote.",
                               day=day, country_id=c.id,
                               payload={"type": "government_fall", "country_id": c.id})
                self.bus.publish(ev)
                self._events.append(ev)

    def run_infrastructure_tick(self, rel_map: dict, country_map: dict) -> None:
        """Yearly application: hospitals feed health_index, schools feed
        education_index. No-op on non-year-boundary days."""
        from app.services.infrastructure.engine import yearly_infra_tick

        if self.time.day_index == 0 or self.time.day_index % 365 != 0:
            return
        for c in country_map.values():
            yearly_infra_tick(c)

    def run_ecology_tick(self, rel_map: dict, country_map: dict) -> None:
        """Pollution growth + seeded disaster rolls for every country.

        Clean-tech level comes from the technology engine's energy domain.
        Disaster events are published to the bus and queued for draining.
        Uses in-memory country_map instead of session.query.
        """
        countries = list(country_map.values())
        day = self.time.day_index

        for c in countries:
            # Clean-tech level: energy domain of the country's pre-loaded
            # technology domains (no ORM lookup in the hot loop).
            clean_level = 0
            for dom in getattr(c, "technology_domains", []) or []:
                if getattr(dom, "name", None) == "energy":
                    clean_level = dom.level or 0
                    break
            update_pollution(c, self.session, clean_tech_level=clean_level,
                             profile=getattr(c, "ecology_profile", None))

        for c in countries:
            ev = roll_disaster(self, day=day, seed_base=f"W1:{c.id}",
                               profile=getattr(c, "ecology_profile", None))
            if ev is not None:
                self.bus.publish(ev)
                self._events.append(ev)

    def run_diplomacy_tick(self, rel_map: dict, country_map: dict) -> None:
        """Diplomacy sub-engine: per-tick mean-reversion drift plus
        rule-based AI war declarations.

        Drift runs every tick using the in-memory rel_map; the AI evaluates
        the ``"war"`` decision point per country and, on ``declare_war``,
        mutates state only through the diplomacy service and publishes
        a GameEvent. Engine order: diplomacy+AI after politics.
        """
        from app.services.diplomacy.relations import drift_from_map, declare_war_from_map
        from app.services.ai.decision_engine import AIDecisionEngine

        day = self.time.day_index
        # Use in-memory rel_map for drift — drift needs score baselines which
        # are already in the relation objects kept in rel_map.
        drift_from_map(rel_map)

        engine = AIDecisionEngine(country_map, rel_map, "W1")
        for c in country_map.values():
            result = engine.decide(c, "war", day)
            if result.action != "declare_war":
                continue
            target_id = result.payload.get("target")
            if not target_id:
                continue
            # Use rel_map for the diplomacy operations
            declare_war_from_map(rel_map, c.id, target_id, day=day, session=self.session)
            ev = GameEvent(category="politics", title=f"War declared",
                           description=f"{c.id} declared war on {target_id} on day {day}.",
                           day=day, country_id=c.id,
                           payload={"type": "war", "country_id": c.id,
                                    "target_id": target_id})
            self.bus.publish(ev)
            self._events.append(ev)

    def run_regions_tick(self, rel_map: dict, country_map: dict) -> None:
        """Check all regions for unrest; emit events and apply
        country-level penalties."""
        from app.services.regions.engine import run_regions_tick

        day = self.time.day_index
        for c in country_map.values():
            events = run_regions_tick(c, day=day)
            for ev in events:
                self.bus.publish(ev)
                self._events.append(ev)

    def run_technology_tick(self, rel_map: dict, country_map: dict) -> None:
        """No per-tick action needed; tech_multiplier is read during
        economy tick's GDP computation, and invest_rd is called inside
        run_economy_tick. This placeholder preserves engine order."""
        pass

    def run_military_tick(self, rel_map: dict, country_map: dict) -> None:
        """Resolve one battle per at-war pair, manage front progress,
        and handle war endings (occupation, capitulation, truce).

        Stall semantics: stall_days counts game days since the front
        last set a new |progress| record. A battle that sets a record
        resets it to 0; a battle without a record (the winner flipped
        back, near-equal strengths) grows it by the days elapsed since
        the last battle. A front stalled for Front.STALE_DAYS ends as
        a truce — checked BEFORE the battle gate so the stale path is
        reachable even while the battle cooldown still holds.
        """
        from app.models.military import Front
        from app.services.military.conflicts import (
            resolve_conflict, end_war, _get_or_create_front,
            FRONT_PROGRESS_STEP)

        day = self.time.day_index
        resolved_any = False
        # Use in-memory rel_map: iterate over all canonical pairs
        # sorted by key to maintain deterministic ordering
        for key in sorted(rel_map.keys()):
            rel = rel_map[key]
            if not getattr(rel, 'at_war', False):
                continue

            att, def_ = key[0], key[1]
            front = (self.session.query(Front)
                     .filter(Front.att_id == att, Front.def_id == def_)
                     .one_or_none())

            # Stale check before the battle gate: a stalled front ends
            # as a truce even if no battle is due this tick.
            if front is not None and front.is_stale():
                resolved_any = True
                end_war(self, att, def_, "att", "truce", day)
                continue

            if (rel.resolved_day or 0) > day - WAR_RESOLUTION_COOLDOWN_DAYS:
                continue

            resolved_any = True
            if front is None:
                front = _get_or_create_front(self.session, att, def_, day)

            # Resolve battle
            outcome = resolve_conflict(self, att, def_, day=day, seed="W1")
            rel.resolved_day = day

            # Update front progress: step = FRONT_PROGRESS_STEP + edge.
            # edge is in [0, 1], so a battle moves the front ~8-9 points.
            prev_abs = abs(front.progress)
            prev_last = front.last_battle_day
            progress_delta = FRONT_PROGRESS_STEP + outcome.edge
            if outcome.winner == att:
                front.progress += progress_delta
            else:
                front.progress -= progress_delta

            # Stall: a new |progress| record resets the counter;
            # otherwise it grows by the days since the last battle.
            if abs(front.progress) > prev_abs:
                front.stall_days = 0
            else:
                front.stall_days += day - prev_last
            front.last_battle_day = day

            ev = GameEvent(
                category="military",
                title=f"Battle {'won' if outcome.winner == att else 'lost'} by {att}",
                description=(f"{att} vs {def_}: {outcome.winner} prevails "
                             f"(day {day}, front progress: {front.progress:.1f})."),
                day=day, country_id=att,
                payload={"type": "battle", "attacker_id": att,
                         "defender_id": def_, "winner_id": outcome.winner,
                         "front_progress": front.progress},
            )
            self.bus.publish(ev)
            self._events.append(ev)

            # Check war ending conditions
            if front.attacker_won():
                end_war(self, att, def_, "att", "occupation", day)
            elif front.defender_won():
                end_war(self, att, def_, "def", "capitulation", day)
            elif front.is_stale():
                # Stale front: truce without reparations
                end_war(self, att, def_, "att", "truce", day)

        # Only persist when a battle actually happened this tick; the
        # run_tick() commit at tick end covers the no-change case.
        if resolved_any:
            self.session.commit()
