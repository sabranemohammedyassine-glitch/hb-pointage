"""Safety close time and limit (FR-EXT-05/06): T05."""

from dataclasses import replace
from datetime import time, timedelta

from app.engine.resolver import build
from app.engine.safety import close_limit, close_time, max_close_at
from tests.unit.engine.helpers import SIEGE, TUESDAY, TZ, at

IN = at(TUESDAY, 8, 30)
LIMIT = at(TUESDAY, 23)
PLANNED = at(TUESDAY, 16, 30)


def test_max_close_at_same_day_and_after_midnight() -> None:
    rd = build(TUESDAY, replace(SIEGE, max_close_time=time(23)), "EMPLOYEE", None, TZ, None)
    assert max_close_at(rd) == at(TUESDAY, 23)
    night = replace(SIEGE, start_time=time(20), end_time=time(8), max_close_time=time(10))
    rd = build(TUESDAY, night, "EMPLOYEE", None, TZ, None)
    assert max_close_at(rd) == at(TUESDAY + timedelta(days=1), 10)
    assert max_close_at(build(TUESDAY, SIEGE, "EMPLOYEE", None, TZ, None)) is None
    assert max_close_at(None) is None


def test_close_limit_prefers_schedule_after_the_in() -> None:
    assert close_limit(IN, LIMIT, 960) == LIMIT
    assert close_limit(IN, at(TUESDAY, 7), 960) == IN + timedelta(minutes=960)
    assert close_limit(IN, None, 600) == IN + timedelta(minutes=600)


def test_policies() -> None:
    assert close_time("PLANNED_END", IN, LIMIT, PLANNED, None) == PLANNED
    assert close_time("PLANNED_END", IN, LIMIT, None, None) == LIMIT
    last = at(TUESDAY, 12)
    assert close_time("LAST_KNOWN_INSIDE", IN, LIMIT, PLANNED, last) == last
    assert close_time("LAST_KNOWN_INSIDE", IN, LIMIT, PLANNED, None) == LIMIT
    assert close_time("NONE", IN, LIMIT, PLANNED, last) is None


def test_close_time_is_clamped_between_in_and_limit() -> None:
    late_in = at(TUESDAY, 18)
    assert close_time("PLANNED_END", late_in, LIMIT, PLANNED, None) == late_in
    assert close_time("PLANNED_END", IN, at(TUESDAY, 12), PLANNED, None) == at(TUESDAY, 12)
