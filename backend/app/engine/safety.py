"""Safety close — FR-EXT-05/06 (SDD §9.5). Pure functions, no I/O.

A day still open after its limit gets a server-created OUT. The limit is the schedule's
maximum close time, else the IN plus the maximum shift. The time of that OUT follows the
rule set's `safety_close_policy`; `NONE` inserts nothing and only flags the day.
"""

from datetime import datetime, timedelta
from typing import Literal

from app.engine.timeutil import local_combine
from app.engine.types import ResolvedDay

SafetyPolicy = Literal["PLANNED_END", "LAST_KNOWN_INSIDE", "NONE"]


def max_close_at(rd: ResolvedDay | None) -> datetime | None:
    """First occurrence of the day's `max_close_time` after its expected start."""
    if rd is None or rd.spec is None or rd.spec.max_close_time is None or rd.expected_in is None:
        return None
    at = local_combine(rd.work_date, rd.spec.max_close_time, rd.tz)
    if at <= rd.expected_in:
        at = local_combine(rd.work_date + timedelta(days=1), rd.spec.max_close_time, rd.tz)
    return at


def close_limit(open_in: datetime, limit_at: datetime | None, max_shift_minutes: int) -> datetime:
    """When an open day must be closed: the schedule's max close time when it falls after
    the IN, else the IN plus the maximum shift."""
    if limit_at is not None and limit_at > open_in:
        return limit_at
    return open_in + timedelta(minutes=max_shift_minutes)


def close_time(
    policy: SafetyPolicy,
    actual_in: datetime,
    limit: datetime,
    expected_out: datetime | None,
    last_inside: datetime | None,
) -> datetime | None:
    """Exit time of the safety OUT, never before the IN nor after the limit."""
    if policy == "NONE":
        return None
    t = (expected_out if policy == "PLANNED_END" else last_inside) or limit
    return min(max(t, actual_in), limit)
