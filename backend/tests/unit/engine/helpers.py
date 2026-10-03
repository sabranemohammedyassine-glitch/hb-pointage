from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from app.engine.types import DaySpec, EnginePunch, PlanAssignment, SchedulePlan

TZ = "Africa/Casablanca"
Z = ZoneInfo(TZ)
TUESDAY = date(2026, 5, 12)
SIEGE = DaySpec(working=True, start_time=time(8, 30), end_time=time(16, 30), break_minutes=30)


def at(day: date, hh: int, mm: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=Z)


def punch(pid: int, kind: str, when: datetime) -> EnginePunch:
    return EnginePunch(pid, kind, when)  # type: ignore[arg-type]


def plan(spec: DaySpec = SIEGE, schedule_type: str = "FIXED", pid: int = 1) -> SchedulePlan:
    return SchedulePlan(
        id=pid,
        version=1,
        schedule_type=schedule_type,
        days={d: spec for d in range(1, 6)},  # type: ignore[arg-type]
    )


def assigned(
    p: SchedulePlan, start: date = date(2026, 1, 1), end: date | None = None
) -> PlanAssignment:
    return PlanAssignment(p, start, end)
