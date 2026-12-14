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
        return None

    def all_countries(self):
        return []
