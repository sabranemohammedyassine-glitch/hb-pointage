from datetime import date, datetime, time, timedelta

from app.engine.resolver import resolve
from app.engine.timeutil import attach, attach_window, floor_min, minutes_between, shift_bounds
from app.engine.types import DaySpec, ResolverContext, SchedulePlan
from tests.unit.engine.helpers import TUESDAY, TZ, Z, assigned, at, plan, punch

WEDNESDAY = TUESDAY + timedelta(days=1)


def test_floor_and_minutes() -> None:
    t = datetime(2026, 5, 12, 8, 42, 59, 999, tzinfo=Z)
    assert floor_min(t) == at(TUESDAY, 8, 42)
    assert minutes_between(t, at(TUESDAY, 17, 48)) == 546
    assert minutes_between(at(TUESDAY, 9), at(TUESDAY, 8)) == -60


def test_shift_bounds_cross_midnight() -> None:
    start, end = shift_bounds(TUESDAY, time(22), time(6), TZ)
    assert (start, end) == (at(TUESDAY, 22), at(WEDNESDAY, 6))
    start, end = shift_bounds(TUESDAY, time(8), time(8), TZ)  # 24 h guard shift
    assert end - start == timedelta(hours=24)


def test_ramadan_clock_change_is_handled() -> None:
    # Morocco goes from UTC+1 to UTC+0 for Ramadan at 03:00 on 15 February 2026: the
    # 22:00-06:00 night that crosses the change lasts 9 real hours.
    start, end = shift_bounds(date(2026, 2, 14), time(22), time(6), TZ)
    assert minutes_between(start, end) == 540
    same_zone_in = datetime(2026, 2, 14, 22, tzinfo=Z)
    same_zone_out = datetime(2026, 2, 15, 6, tzinfo=Z)
    assert minutes_between(same_zone_in, same_zone_out) == 540


def _night_windows() -> list:  # type: ignore[type-arg]
    night = DaySpec(working=True, start_time=time(22), end_time=time(6))
    ctx = ResolverContext(
        tz=TZ,
        employee=(
            assigned(
                SchedulePlan(1, 1, "SHIFT", {0: night}, rotation_slots=1, rotation_slot_days=1)
            ),
        ),
    )
    return [attach_window(resolve(d, ctx), 240, 960) for d in (TUESDAY, WEDNESDAY)]


def test_night_shift_punches_attach_to_start_date() -> None:
    windows = _night_windows()
    got = attach(
        [punch(1, "IN", at(TUESDAY, 21, 50)), punch(2, "OUT", at(WEDNESDAY, 6, 5))], windows, TZ
    )
    assert got == {1: TUESDAY, 2: TUESDAY}


def test_out_goes_to_open_day_and_in_to_latest_window() -> None:
    windows = _night_windows()
    got = attach([punch(1, "IN", at(WEDNESDAY, 21, 58))], windows, TZ)
    assert got == {1: WEDNESDAY}


def test_without_schedule_punches_use_local_date_or_open_day() -> None:
    got = attach([punch(1, "IN", at(TUESDAY, 20)), punch(2, "OUT", at(WEDNESDAY, 2))], [], TZ)
    assert got == {1: TUESDAY, 2: TUESDAY}
    assert attach_window(None, 240, 960) is None
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan()),))
    assert attach_window(resolve(date(2026, 5, 17), ctx), 240, 960) is None  # rest day
