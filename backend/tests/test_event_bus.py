from app.simulation.events.event import GameEvent
from app.simulation.events.event_bus import EventBus


def test_publish_respects_categories():
    bus = EventBus()
    economy_events, all_events = [], []

    bus.subscribe("economy", economy_events.append)
    bus.subscribe("*", all_events.append)

    e1 = GameEvent(category="economy", title="a", day=1)
    e2 = GameEvent(category="politics", title="b", day=1)

    assert bus.publish(e1) == 2
    assert bus.publish(e2) == 1
    assert [e.title for e in economy_events] == ["a"]
    assert [e.title for e in all_events] == ["a", "b"]


def test_no_subscribers_returns_zero():
    bus = EventBus()
    assert bus.publish(GameEvent(category="x", title="t", day=0)) == 0
