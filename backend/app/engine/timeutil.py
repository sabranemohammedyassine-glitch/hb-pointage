"""Time utilities — DE-ENG-07 (SDD §9.4). Pure functions, no I/O."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.engine.types import EnginePunch, ResolvedDay

MINUTE = timedelta(minutes=1)


def floor_min(at: datetime) -> datetime:
    """The instant floored to the minute, in UTC.

    Engine arithmetic is done in UTC: Python subtracts and compares two datetimes that
    share one ZoneInfo by wall-clock time, which is wrong across a clock change.
    """
    return at.astimezone(UTC).replace(second=0, microsecond=0)


def minutes_between(start: datetime, end: datetime) -> int:
    """Whole minutes from `start` to `end`, both floored to the minute (may be negative)."""
    return int((floor_min(end) - floor_min(start)).total_seconds() // 60)


def local_combine(day: date, at: time, tz: str) -> datetime:
    """Site-local wall time on `day`, as a UTC instant (handles DST/Ramadan shifts)."""
    return datetime.combine(day, at, tzinfo=ZoneInfo(tz)).astimezone(UTC)


def shift_bounds(day: date, start: time, end: time, tz: str) -> tuple[datetime, datetime]:
    """Expected in/out; an end at or before the start is on the next day (BR-12)."""
    end_day = day + timedelta(days=1) if end <= start else day
    return local_combine(day, start, tz), local_combine(end_day, end, tz)


def local_date(at: datetime, tz: str) -> date:
    return at.astimezone(ZoneInfo(tz)).date()


def minutes_of(intervals: Iterable[tuple[datetime, datetime]]) -> Iterable[datetime]:
    """Every minute start covered by the given [start, end) intervals, in order."""
    for start, end in intervals:
        t = floor_min(start)
        stop = floor_min(end)
        while t < stop:
            yield t
            t += MINUTE


@dataclass(frozen=True)
class AttachWindow:
    """Punches in [start, end) may belong to `work_date` (DE-DB-03)."""

    work_date: date
    start: datetime
    end: datetime


def attach_window(
    rd: ResolvedDay | None, early_min: int, max_shift_min: int
) -> AttachWindow | None:
    """From expected_in - attach_early to expected_in + max shift; None without hours."""
    if rd is None or rd.expected_in is None:
        return None
    start = rd.expected_in - timedelta(minutes=early_min)
    return AttachWindow(rd.work_date, start, rd.expected_in + timedelta(minutes=max_shift_min))


def attach(
    punches: Sequence[EnginePunch], windows: Sequence[AttachWindow], tz: str
) -> dict[int, date]:
    """Work date of each punch (BR-12, SDD §9.4).

    Punches are walked in time order. An OUT goes to the day of the open IN, when there is
    one. Otherwise a punch goes to the day whose window contains it — the latest such day
    for an IN, the earliest for an OUT — and failing that to its own local date.
    """
    result: dict[int, date] = {}
    open_day: date | None = None
    for p in sorted(punches, key=lambda p: (p.at, p.id)):
        inside = [w.work_date for w in windows if w.start <= p.at < w.end]
        if p.punch_type == "OUT" and open_day is not None:
            day = open_day
        elif inside:
            day = max(inside) if p.punch_type == "IN" else min(inside)
        else:
            day = local_date(p.at, tz)
        result[p.id] = day
        open_day = day if p.punch_type == "IN" else None
    return result
