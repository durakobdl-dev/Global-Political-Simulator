"""News service — turns game events into deterministic headlines.

Subscribes to every event on the EventBus (category ``"*"``). Wording is
picked from per-category templates by a day-seed, so the same event
always produces the same headline. The same
``(category, country_id, event_type)`` triple is suppressed for 3 days
after it was last published.
"""
from __future__ import annotations

import random

from app.models.news import NewsItem

DEDUPE_DAYS = 3

# Wording per category; unknown categories fall back to the generic list.
NEWS_TEMPLATES: dict[str, list[str]] = {
    "economy": [
        "{country} slides into recession",
        "Markets slump as {country}'s economy contracts",
        "{country} enters a downturn",
    ],
    "politics": [
        "Political turmoil grips {country}",
        "Government crisis erupts in {country}",
        "{country} faces a political shake-up",
    ],
    "military": [
        "Battle lines drawn near {country}",
        "Armed clash breaks out around {country}",
        "{country} mobilizes its forces",
    ],
    "diplomacy": [
        "{country} opens new diplomatic channels",
        "Talks resume involving {country}",
        "Diplomatic breakthrough for {country}",
    ],
    "ecology": [
        "Environmental crisis hits {country}",
        "Disaster strikes {country}",
        "Eco-alarm sounded over {country}",
    ],
}
_FALLBACK_TEMPLATES: list[str] = [
    "Unusual developments in {country}",
    "{country} makes headlines",
]

_BODY_TEMPLATES: list[str] = [
    "According to official sources, the situation in {country} is developing "
    "rapidly and authorities are monitoring the situation closely.",
    "Witnesses report major events unfolding in {country}; further details "
    "are emerging.",
    "Analysts say the developments in {country} will have wide-reaching "
    "consequences for the region.",
]


class NewsService:
    def __init__(self, session, bus, world_id: str = "W1"):
        self._session = session
        self._world_id = world_id
        bus.subscribe("*", self.ingest)

    # -- ingestion -------------------------------------------------------
    def ingest(self, event) -> NewsItem | None:
        """Create a headline for ``event`` unless the triple was seen
        within the last ``DEDUPE_DAYS`` days. Returns the item or None."""
        ptype = (event.payload or {}).get("type", "")
        country_id = event.country_id
        key_day = self._latest_day(event.category, country_id, ptype)
        if key_day is not None and event.day <= key_day + DEDUPE_DAYS:
            return None

        name = self._country_name(country_id)
        rng = random.Random(
            f"{self._world_id}:{event.day}:{event.category}:{ptype}:{country_id or '-'}")
        templates = NEWS_TEMPLATES.get(event.category, _FALLBACK_TEMPLATES)
        title = rng.choice(templates).format(country=name)
        body = rng.choice(_BODY_TEMPLATES).format(country=name)

        item = NewsItem(
            day=event.day,
            category=event.category,
            country_id=country_id,
            event_type=ptype,
            title=title,
            body=body,
            event_id=event.id,
        )
        self._session.add(item)
        self._session.commit()
        return item

    def _latest_day(self, category: str, country_id, ptype: str) -> int | None:
        row = (self._session.query(NewsItem.day)
               .filter(NewsItem.category == category,
                       NewsItem.country_id == country_id,
                       NewsItem.event_type == ptype)
               .order_by(NewsItem.day.desc()).first())
        return row[0] if row else None

    def _country_name(self, country_id) -> str:
        if not country_id:
            return "the region"
        from app.models.country import Country
        c = self._session.get(Country, country_id)
        return c.name if c is not None else country_id

    # -- queries ---------------------------------------------------------
    def latest(self, limit: int = 50) -> list[NewsItem]:
        return (self._session.query(NewsItem)
                .order_by(NewsItem.day.desc(), NewsItem.id.desc())
                .limit(limit).all())

    def count_for(self, country_id: str, event_type: str) -> int:
        return (self._session.query(NewsItem)
                .filter(NewsItem.country_id == country_id,
                        NewsItem.event_type == event_type)
                .count())
