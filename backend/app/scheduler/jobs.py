"""APScheduler replaces Celery+Redis entirely in dev and prod."""
from apscheduler.schedulers.background import BackgroundScheduler
from app.database.db import SessionLocal

_scheduler = None


def _tick_job():
    from app.simulation.world.game_world import GameWorld

    with SessionLocal() as s:
        GameWorld.from_session(s).run_tick()
        s.commit()


def start_scheduler(seconds: int):
    global _scheduler
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        _tick_job, "interval", seconds=seconds, id="tick", max_instances=1,
        replace_existing=True,
    )
    _scheduler.start()


def shutdown_scheduler():
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
