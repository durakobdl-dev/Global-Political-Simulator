"""EventBus — pub/sub keyed by category. v1 self-comparison bug fixed."""
from typing import Callable, List, Tuple


class EventBus:
    def __init__(self):
        self._subscribers: List[Tuple[str, Callable]] = []

    def subscribe(self, category: str, handler: Callable) -> None:
        self._subscribers.append((category, handler))

    def publish(self, event) -> int:
        delivered = 0
        for sub_category, handler in self._subscribers:
            if sub_category == event.category or sub_category == "*":
                handler(event)
                delivered += 1
        return delivered
