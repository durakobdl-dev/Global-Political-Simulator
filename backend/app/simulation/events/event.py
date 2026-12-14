"""GameEvent dataclass — plain, immutable-ish value object."""
from dataclasses import dataclass, field
from typing import Optional, Any
from uuid import uuid4


@dataclass
class GameEvent:
    category: str
    title: str = ""
    description: str = ""
    day: int = 0
    country_id: Optional[str] = None
    payload: dict = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))
