"""Inflation — Phillips-lite: π' = π + α(unemployment gap) + β(money growth).

Bounded to [−5, 100]; π > 50% emits an ``economy`` crisis event.
"""
from app.simulation.events.event import GameEvent

ALPHA = 0.15   # unemployment gap coefficient
BETA = 0.10    # money-growth coefficient
TARGET_UNEMPLOYMENT = 5.0
MIN, MAX = -5.0, 100.0
CRISIS_LEVEL = 50.0


def update_inflation(country, money_growth: float = 0.0, day: int = 0) -> list:
    gap = TARGET_UNEMPLOYMENT - (country.unemployment_pct or TARGET_UNEMPLOYMENT)
    new_pi = country.inflation_pct + ALPHA * gap + BETA * money_growth
    new_pi = max(MIN, min(MAX, new_pi))
    country.inflation_pct = new_pi

    events = []
    if new_pi > CRISIS_LEVEL:
        events.append(
            GameEvent(
                category="economy",
                title=f"High inflation in {country.name or country.id}",
                description=f"Inflation reached {new_pi:.1f}% in {country.id}.",
                day=day,
                country_id=country.id,
                payload={"type": "inflation_crisis", "inflation_pct": new_pi},
            )
        )
    return events
