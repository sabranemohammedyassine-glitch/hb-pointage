"""Engine acceptance scenarios (SRS §8.2): T13 golden, T01-T04, T10, T11, T20.

They go through the resolver and the calculator exactly as the attendance service does,
with site-local times in Africa/Casablanca.
"""

from dataclasses import replace
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.engine.calculator import compute_day
from app.engine.resolver import resolve
from app.engine.types import (
    DayInput,
    DayResult,
    DaySpec,
    EnginePunch,
    PlanAssignment,
    ResolverContext,
    Rules,
    SchedulePlan,
)

TZ = "Africa/Casablanca"
Z = ZoneInfo(TZ)

# 12 May 2026 is a Tuesday; 17 May a Sunday.
TUESDAY = date(2026, 5, 12)
SUNDAY = date(2026, 5, 17)

SIEGE = DaySpec(working=True, start_time=time(8, 30), end_time=time(16, 30), break_minutes=30)


def fixed(spec: DaySpec = SIEGE, weekdays: range = range(1, 6)) -> SchedulePlan:
    return SchedulePlan(id=1, version=1, schedule_type="FIXED", days={d: spec for d in weekdays})


def at(day: date, hh: int, mm: int) -> datetime:
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=Z)


def punches(*times: tuple[str, datetime]) -> tuple[EnginePunch, ...]:
    return tuple(EnginePunch(i + 1, kind, t) for i, (kind, t) in enumerate(times))  # type: ignore[arg-type]


def run(
    day: date,
    plan: SchedulePlan | None,
    ps: tuple[EnginePunch, ...],
    rules: Rules | None = None,
    holidays: dict[date, str] | None = None,
) -> DayResult:
    rules = rules or Rules()
    ctx = ResolverContext(
        tz=TZ,
        employee=(PlanAssignment(plan, date(2026, 1, 1)),) if plan else (),
        holidays=holidays or {},
    )
    rd = resolve(day, ctx)
    return compute_day(
        DayInput(
            work_date=day,
            tz=TZ,
            resolved=rd,
            punches=ps,
            rules=rules,
            holidays=frozenset((holidays or {}).keys()),
            as_of=at(day, 23, 59).replace(year=day.year + 1),
        )
    )


# --- T13: the §8 reference case (golden) -------------------------------------------


def t13(rules: Rules | None = None, spec: DaySpec = SIEGE) -> DayResult:
    return run(
        TUESDAY,
        fixed(spec),
        punches(("IN", at(TUESDAY, 8, 42)), ("OUT", at(TUESDAY, 17, 48))),
        rules,
    )


def test_t13_golden() -> None:
    r = t13()
    assert (r.late_min, r.early_min) == (12, 0)
    assert r.gross_min == 546  # 9h06
    assert r.break_min == 30
    assert r.net_min == 516  # 8h36
    assert r.target_min == 450  # 7h30
    assert r.normal_min == 450
    assert r.surplus_net_min == 66  # 1h06
    assert r.after_end_min == 78  # 1h18
    assert r.ot_candidate_min == 66
    assert dict(r.ot_by_category) == {"WORKDAY_DAY": 66}
    assert r.day_kind == "WORKDAY"
    assert r.status == "PENDING_VALIDATION" and r.validation_status == "PENDING"
    assert r.ot_retained_min is None


def test_t13_after_scheduled_end_mode() -> None:
    r = t13(Rules(overtime_mode="AFTER_SCHEDULED_END"))
    assert r.ot_candidate_min == 78
    assert r.surplus_net_min == 66  # both values are always stored (FR-CAL-04)


@pytest.mark.parametrize(
    ("tol", "mode", "retained"),
    [(10, "FULL", 12), (10, "MINUS_TOLERANCE", 2), (15, "FULL", 0), (15, "MINUS_TOLERANCE", 0)],
)
def test_t13_tolerance_variants(tol: int, mode: str, retained: int) -> None:
    r = t13(Rules(late_mode=mode), replace(SIEGE, tol_late_min=tol))  # type: ignore[arg-type]
    assert r.late_min == 12 and r.late_retained_min == retained


def test_t13_automatic_validation_retains_ot() -> None:
    r = t13(Rules(ot_validation="AUTOMATIC"))
    assert r.ot_retained_min == 66 and r.status == "VALID"


# --- T01-T04 ------------------------------------------------------------------------


def test_t01_normal_day_is_valid() -> None:
    r = run(TUESDAY, fixed(), punches(("IN", at(TUESDAY, 8, 30)), ("OUT", at(TUESDAY, 16, 30))))
    assert r.status == "VALID" and not r.anomalies
    assert (r.gross_min, r.break_min, r.net_min, r.normal_min) == (480, 30, 450, 450)
    # 10 minutes of surplus but no validation needed below the threshold.
    spec = replace(SIEGE, ot_threshold_min=15)
    r = run(TUESDAY, fixed(spec), punches(("IN", at(TUESDAY, 8, 25)), ("OUT", at(TUESDAY, 16, 35))))
    assert r.ot_candidate_min == 0 and r.status == "VALID"


def test_t02_late_within_and_beyond_tolerance() -> None:
    spec = replace(SIEGE, tol_late_min=10)
    within = run(
        TUESDAY, fixed(spec), punches(("IN", at(TUESDAY, 8, 38)), ("OUT", at(TUESDAY, 16, 30)))
    )
    beyond = run(
        TUESDAY, fixed(spec), punches(("IN", at(TUESDAY, 8, 55)), ("OUT", at(TUESDAY, 16, 30)))
    )
    assert (within.late_min, within.late_retained_min) == (8, 0)
    assert (beyond.late_min, beyond.late_retained_min) == (25, 25)


def test_t03_early_departure() -> None:
    spec = replace(SIEGE, tol_early_min=5)
    r = run(TUESDAY, fixed(spec), punches(("IN", at(TUESDAY, 8, 30)), ("OUT", at(TUESDAY, 15, 50))))
    assert (r.early_min, r.early_retained_min) == (40, 40)
    assert r.normal_min == r.net_min == 410 and r.surplus_net_min == 0


def test_t04_threshold_drops_or_keeps_untracked() -> None:
    spec = replace(SIEGE, ot_threshold_min=30)
    ps = punches(("IN", at(TUESDAY, 8, 30)), ("OUT", at(TUESDAY, 16, 50)))
    dropped = run(TUESDAY, fixed(spec), ps)
    kept = run(TUESDAY, fixed(spec), ps, Rules(below_threshold_policy="UNTRACKED"))
    assert dropped.surplus_net_min == 20 and dropped.ot_candidate_min == 0
    assert dropped.untracked_surplus_min == 0
    assert kept.ot_candidate_min == 0 and kept.untracked_surplus_min == 20


# --- T10: night shift across midnight -----------------------------------------------


def test_t10_night_shift_attached_to_start_date() -> None:
    night = DaySpec(working=True, start_time=time(22, 0), end_time=time(6, 0), break_minutes=30)
    plan = SchedulePlan(
        id=2,
        version=1,
        schedule_type="SHIFT",
        days={0: night},
        rotation_slots=1,
        rotation_slot_days=1,
    )
    next_day = date(2026, 5, 13)
    r = run(TUESDAY, plan, punches(("IN", at(TUESDAY, 21, 55)), ("OUT", at(next_day, 7, 0))))
    assert r.work_date == TUESDAY
    assert r.expected_in == at(TUESDAY, 22, 0) and r.expected_out == at(next_day, 6, 0)
    assert (r.gross_min, r.net_min, r.target_min) == (545, 515, 450)
    assert r.surplus_net_min == 65 and r.after_end_min == 60
    # The last 65 worked minutes run 05:55-07:00: 5 night minutes, 60 day minutes.
    assert dict(r.ot_by_category) == {"WORKDAY_NIGHT": 5, "WORKDAY_DAY": 60}


# --- T11: public holiday and weekly rest day ------------------------------------------


def test_t11_worked_public_holiday() -> None:
    r = run(
        TUESDAY,
        fixed(),
        punches(("IN", at(TUESDAY, 9, 0)), ("OUT", at(TUESDAY, 13, 0))),
        holidays={TUESDAY: "Fête du Travail"},
    )
    assert r.day_kind == "HOLIDAY" and r.target_min == 0
    assert r.surplus_net_min == r.ot_candidate_min == 240
    assert dict(r.ot_by_category) == {"HOLIDAY_DAY": 240}
    assert r.status == "PENDING_VALIDATION"


def test_t11_worked_rest_day() -> None:
    r = run(SUNDAY, fixed(), punches(("IN", at(SUNDAY, 18, 0)), ("OUT", at(SUNDAY, 23, 0))))
    assert r.day_kind == "REST"
    assert dict(r.ot_by_category) == {"REST_DAY": 180, "REST_NIGHT": 120}


def test_t11_holiday_without_punches_is_off() -> None:
    r = run(TUESDAY, fixed(), (), holidays={TUESDAY: "Fête du Travail"})
    assert r.status == "OFF" and r.day_kind == "HOLIDAY"


# --- T20: employee without a schedule ---------------------------------------------------


def test_t20_no_schedule() -> None:
    r = run(TUESDAY, None, punches(("IN", at(TUESDAY, 9, 0)), ("OUT", at(TUESDAY, 17, 0))))
    assert [a.code for a in r.anomalies] == ["NO_SCHEDULE"]
    assert r.target_min == 0 and r.normal_min == 0
    assert r.surplus_net_min == r.ot_candidate_min == 480
    assert r.status == "PENDING_VALIDATION"


def test_t20_no_schedule_counted_as_normal_when_configured() -> None:
    r = run(
        TUESDAY,
        None,
        punches(("IN", at(TUESDAY, 9, 0)), ("OUT", at(TUESDAY, 17, 0))),
        Rules(no_schedule_policy="NORMAL"),
    )
    assert r.normal_min == 480 and r.ot_candidate_min == 0
