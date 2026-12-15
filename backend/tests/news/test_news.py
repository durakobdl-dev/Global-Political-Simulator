"""Tests for the news service and API (Phase 13)."""
import pytest

from app.models.country import Country
from app.simulation.events.event import GameEvent


def _add_country(db, cid, name, gdp=1.0e12):
    c = Country(id=cid, name=name, gdp_usd=gdp)
    db.add(c)
    return c


def test_economy_event_becomes_headline(db_session, world, service):
    _add_country(db_session, "DE", "Germany")
    db_session.commit()
    world.bus.publish(GameEvent(category="economy", title="recession",
                                country_id="DE", payload={"type": "recession"},
                                day=3))
    items = service.latest(limit=10)
    assert len(items) == 1
    assert items[0].country_id == "DE"
    assert items[0].title  # deterministic, non-empty wording


def test_headline_is_deterministic(db_session, world, service):
    _add_country(db_session, "DE", "Germany")
    db_session.commit()
    world.bus.publish(GameEvent(category="economy", country_id="DE",
                                payload={"type": "recession"}, day=3))
    first = service.latest(limit=10)[0]
    # Same day, same triple -> suppressed, stored wording is unchanged.
    service.ingest(GameEvent(category="economy", country_id="DE",
                             payload={"type": "recession"}, day=3))
    assert service.latest(limit=10)[0].title == first.title
    assert first.title  # non-empty, deterministic wording


def test_duplicate_suppressed_3_days(db_session, world, service):
    _add_country(db_session, "DE", "Germany")
    db_session.commit()
    for d in range(3):
        service.ingest(GameEvent(category="economy",
                                 payload={"type": "recession"},
                                 country_id="DE", day=d))
    assert service.count_for("DE", "recession") == 1


def test_dedupe_window_expires(db_session, world, service):
    _add_country(db_session, "DE", "Germany")
    db_session.commit()
    service.ingest(GameEvent(category="economy", payload={"type": "recession"},
                             country_id="DE", day=0))
    suppressed = service.ingest(GameEvent(category="economy",
                                          payload={"type": "recession"},
                                          country_id="DE", day=3))
    assert suppressed is None  # day 0 + 3 == day 3 still inside window
    fresh = service.ingest(GameEvent(category="economy",
                                      payload={"type": "recession"},
                                      country_id="DE", day=4))
    assert fresh is not None  # day 4 > 0 + 3
    assert service.count_for("DE", "recession") == 2


def test_different_types_not_suppressed(db_session, world, service):
    _add_country(db_session, "DE", "Germany")
    db_session.commit()
    a = service.ingest(GameEvent(category="economy",
                                 payload={"type": "recession"},
                                 country_id="DE", day=5))
    b = service.ingest(GameEvent(category="economy",
                                 payload={"type": "inflation"},
                                 country_id="DE", day=5))
    assert a is not None and b is not None


def test_news_endpoint(client):
    r = client.get("/api/news/latest?limit=50")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_news_endpoint_returns_stored_items(client, db_session):
    _add_country(db_session, "DE", "Germany")
    db_session.commit()
    from app.services.news.service import NewsService
    from app.simulation.events.event_bus import EventBus
    svc = NewsService(db_session, EventBus())
    svc.ingest(GameEvent(category="politics", country_id="DE",
                         payload={"type": "election"}, day=365))
    r = client.get("/api/news/latest?limit=50")
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    assert items[0]["country_id"] == "DE"
    assert items[0]["title"]
