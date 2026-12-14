from datetime import date
from app.simulation.clock import GameTime


def test_advance_moves_calendar_days():
    t = GameTime(start_date=date(1991, 1, 1))
    t.advance_days(1)
    assert t.current_date == date(1991, 1, 2)
    assert t.day_index == 1

    t.advance_days(364)
    assert t.current_date == date(1992, 1, 1)

