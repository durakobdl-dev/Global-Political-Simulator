"""Game calendar — calendar days only. Real-time pacing lives in the scheduler."""
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass
class GameTime:
    start_date: date

    def __post_init__(self):
        self.current_date = self.start_date

    def advance_days(self, days: int = 1) -> date:
        self.current_date += timedelta(days=days)
        return self.current_date

    @property
    def day_index(self) -> int:
        return (self.current_date - self.start_date).days
