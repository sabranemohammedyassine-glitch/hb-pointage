"""Background worker (SDD §10.3):

- DE-JOB-01 safety close, every 15 minutes;
- DE-JOB-02 recalculation queue, every minute;
- DE-JOB-03 daily days: yesterday and today queued at 02:00 local and at start-up, and
  SCHEDULED days past their planned end queued every 15 minutes (they become ABSENT);
- DE-JOB-04 position retention, weekly (Sunday 03:30 local).

Run with `python -m app.jobs.runner`. Several workers may run: each job takes a PG
advisory lock.
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

import app.models  # noqa: F401  (registers every table, e.g. `device` for punch.device_id)
from app.core.config import get_settings
from app.core.context import configure_logging
from app.core.db import SessionLocal
from app.modules.attendance.daily import anonymise_positions, enqueue_daily, expire_scheduled
from app.modules.attendance.safety import run_safety_close
from app.modules.attendance.service import drain

log = logging.getLogger(__name__)

DRAIN_EVERY_SECONDS = 60
SAFETY_CLOSE_EVERY_MINUTES = 15


def drain_recalc_queue() -> None:
    with SessionLocal() as db:
        total = 0
        while processed := drain(db):
            total += processed
        if total:
            log.info("recalculated %d attendance days", total)


def safety_close() -> None:
    with SessionLocal() as db:
        run_safety_close(db)


def daily_days() -> None:
    with SessionLocal() as db:
        log.info("daily: %d days queued", enqueue_daily(db))


def expire_days() -> None:
    with SessionLocal() as db:
        if queued := expire_scheduled(db):
            log.info("expired scheduled days: %d queued", queued)


def retention() -> None:
    with SessionLocal() as db:
        log.info("retention: %d positions anonymised", anonymise_positions(db))


def main() -> None:
    configure_logging(get_settings().log_level)
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        drain_recalc_queue,
        "interval",
        seconds=DRAIN_EVERY_SECONDS,
        id="drain_recalc_queue",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        safety_close,
        "interval",
        minutes=SAFETY_CLOSE_EVERY_MINUTES,
        id="safety_close",
        max_instances=1,
        coalesce=True,
    )
    tz = get_settings().default_tz
    scheduler.add_job(daily_days, "cron", hour=2, minute=0, timezone=tz, id="nightly_close_day")
    scheduler.add_job(
        expire_days,
        "interval",
        minutes=SAFETY_CLOSE_EVERY_MINUTES,
        id="expire_scheduled",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        retention, "cron", day_of_week="sun", hour=3, minute=30, timezone=tz, id="retention"
    )
    daily_days()  # catch up at start-up
    drain_recalc_queue()
    safety_close()
    scheduler.start()


if __name__ == "__main__":
    main()
