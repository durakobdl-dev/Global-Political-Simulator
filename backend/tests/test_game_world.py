def test_tick_advances(world):
    r = world.run_tick()
    assert world.time.day_index == 1
    assert len(r.events) >= 1

    report = world.run_tick()
    assert world.time.day_index == 2
    assert report.day == 2


def test_paused_tick_does_not_advance(world):
    world.paused = True
    world.run_tick()
    assert world.time.day_index == 0
