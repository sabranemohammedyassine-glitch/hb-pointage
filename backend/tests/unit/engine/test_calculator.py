from dataclasses import replace
from datetime import date, time, timedelta

from app.engine.calculator import break_applied, compute_day, retained
from app.engine.resolver import resolve
from app.engine.types import (
    AbsencePeriod,
    DayInput,
    DayResult,
    DaySpec,
    EnginePunch,
    ResolverContext,
    Rules,
    SchedulePlan,
)
from tests.unit.engine.helpers import SIEGE, TUESDAY, TZ, assigned, at, plan, punch

LATER = at(TUESDAY, 23, 59) + timedelta(days=2)


def run(
    ps: list[EnginePunch],
    ctx: ResolverContext | None = None,
    rules: Rules | None = None,
    as_of: object = LATER,
) -> DayResult:
    ctx = ctx or ResolverContext(tz=TZ, employee=(assigned(plan()),))
    return compute_day(
        DayInput(
            work_date=TUESDAY,
            tz=TZ,
            resolved=resolve(TUESDAY, ctx),
            punches=tuple(ps),
            rules=rules or Rules(),
            as_of=as_of,  # type: ignore[arg-type]
        )
    )


def test_retained_modes() -> None:
    assert retained(12, 10, "FULL") == 12 and retained(12, 10, "MINUS_TOLERANCE") == 2
    assert retained(10, 10, "FULL") == 0


def test_break_modes() -> None:
    assert break_applied(replace(SIEGE, break_mode="NONE"), 500) == 0
    rule = replace(SIEGE, break_mode="RULE", break_minutes=45, break_min_presence=360)
    assert break_applied(rule, 300) == 0 and break_applied(rule, 360) == 45
    assert break_applied(SIEGE, 20) == 20  # never more than gross


def test_empty_day_statuses() -> None:
    before_end = at(TUESDAY, 12)
    assert run([], as_of=before_end).status == "SCHEDULED"
    absent = run([])
    assert absent.status == "ABSENT" and [a.code for a in absent.anomalies] == ["ABSENT"]
    excused = ResolverContext(
        tz=TZ, employee=(assigned(plan()),), absences=(AbsencePeriod(TUESDAY, TUESDAY, "LEAVE"),)
    )
    assert run([], excused).status == "EXCUSED"
    assert run([], ResolverContext(tz=TZ)).status == "OFF"


def test_open_day_is_present_until_max_shift() -> None:
    ps = [punch(1, "IN", at(TUESDAY, 8, 35))]
    r = run(ps, as_of=at(TUESDAY, 12))
    assert r.status == "PRESENT" and r.actual_in == at(TUESDAY, 8, 35) and r.net_min == 0
    stale = run(ps)
    assert stale.status == "TO_REVIEW" and [a.code for a in stale.anomalies] == ["MISSING_OUT"]
    assert stale.actual_out is None and stale.gross_min == 0


def test_lunch_break_pairs_are_summed() -> None:
    r = run(
        [
            punch(1, "IN", at(TUESDAY, 8, 30)),
            punch(2, "OUT", at(TUESDAY, 12, 30)),
            punch(3, "IN", at(TUESDAY, 13, 0)),
            punch(4, "OUT", at(TUESDAY, 17, 0)),
        ]
    )
    assert (r.gross_min, r.break_min, r.net_min, r.after_end_min) == (480, 30, 450, 30)
    assert r.status == "VALID"


def test_missing_in_is_blocking() -> None:
    r = run([punch(1, "OUT", at(TUESDAY, 17))])
    assert r.status == "TO_REVIEW" and r.gross_min == 0


def test_worked_while_absent_counts_as_surplus() -> None:
    ctx = ResolverContext(tz=TZ, absences=(AbsencePeriod(TUESDAY, TUESDAY, "MISSION"),))
    r = run([punch(1, "IN", at(TUESDAY, 9)), punch(2, "OUT", at(TUESDAY, 11))], ctx)
    assert [a.code for a in r.anomalies] == ["WORKED_WHILE_ABSENT"]
    assert r.surplus_net_min == 120 and r.normal_min == 0


def test_worked_holiday_mode_counts_normal() -> None:
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan()),), holidays={TUESDAY: "x"})
    r = run(
        [punch(1, "IN", at(TUESDAY, 9)), punch(2, "OUT", at(TUESDAY, 11))],
        ctx,
        Rules(holiday_work_mode="WORKED_HOLIDAY"),
    )
    assert r.normal_min == 120 and r.ot_candidate_min == 0 and r.status == "VALID"


def test_daily_ceiling_moves_normal_to_surplus() -> None:
    long_day = DaySpec(working=True, start_time=time(8), end_time=time(18), break_minutes=0)
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan(long_day)),))
    r = run(
        [punch(1, "IN", at(TUESDAY, 8)), punch(2, "OUT", at(TUESDAY, 18))],
        ctx,
        Rules(daily_max_normal_min=480),
    )
    assert (r.target_min, r.normal_min, r.surplus_net_min, r.ot_candidate_min) == (
        600,
        480,
        120,
        120,
    )


def test_variable_schedule_late_and_end() -> None:
    flex = DaySpec(
        working=True,
        start_time=time(8),
        end_time=time(19),
        arrival_window_end=time(10),
        target_minutes=450,
        break_minutes=60,
    )
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan(flex, "VARIABLE")),))
    on_time = run([punch(1, "IN", at(TUESDAY, 9, 15)), punch(2, "OUT", at(TUESDAY, 17, 45))], ctx)
    assert on_time.late_min == 0 and on_time.expected_out == at(TUESDAY, 17, 45)
    assert (on_time.net_min, on_time.early_min, on_time.after_end_min) == (450, 0, 0)
    late = run([punch(1, "IN", at(TUESDAY, 10, 20)), punch(2, "OUT", at(TUESDAY, 18, 30))], ctx)
    # Arrival clamped to the window end (10:00) + 7h30 target + 1 h break.
    assert late.late_min == 20 and late.expected_out == at(TUESDAY, 18, 30)
    assert (late.after_end_min, late.net_min, late.surplus_net_min) == (0, 430, 0)


def test_night_minutes_on_following_rest_day() -> None:
    saturday = date(2026, 5, 16)
    night = DaySpec(working=True, start_time=time(22), end_time=time(6), break_minutes=0)
    every_day = SchedulePlan(1, 1, "FIXED", {d: night for d in range(1, 8)})
    ctx = ResolverContext(tz=TZ, employee=(assigned(every_day),))
    r = compute_day(
        DayInput(
            work_date=saturday,
            tz=TZ,
            resolved=resolve(saturday, ctx),
            punches=(
                punch(1, "IN", at(saturday, 22)),
                punch(2, "OUT", at(saturday + timedelta(days=1), 7)),
            ),
            rules=Rules(),
            as_of=LATER + timedelta(days=7),
        )
    )
    assert r.surplus_net_min == 60 and dict(r.ot_by_category) == {"REST_DAY": 60}


def test_punch_flags_become_day_anomalies() -> None:
    ps = [
        EnginePunch(1, "IN", at(TUESDAY, 8, 30), ("OUT_OF_ZONE", "INCOHERENT_SEQUENCE")),
        EnginePunch(2, "OUT", at(TUESDAY, 16, 30), ("UNCLOSED", "AUTO_EXIT_UNCERTAIN")),
    ]
    r = run(ps)
    assert [(a.code, a.punch_id) for a in r.anomalies] == [
        ("OUT_OF_ZONE", 1),
        ("UNCLOSED", 2),
        ("AUTO_EXIT_UNCERTAIN", 2),
    ]
    assert r.status == "TO_REVIEW"  # UNCLOSED and AUTO_EXIT_UNCERTAIN are blocking
    warning_only = run(
        [
            EnginePunch(1, "IN", at(TUESDAY, 8, 30), ("MOCK_LOCATION",)),
            punch(2, "OUT", at(TUESDAY, 16, 30)),
        ]
    )
    assert warning_only.status == "VALID"


def test_open_day_closes_at_the_schedule_max_close_time() -> None:
    late = replace(SIEGE, max_close_time=time(18))
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan(late)),))
    ps = [punch(1, "IN", at(TUESDAY, 8, 30))]
    assert run(ps, ctx, as_of=at(TUESDAY, 17, 59)).status == "PRESENT"
    stale = run(ps, ctx, as_of=at(TUESDAY, 18))
    assert stale.status == "TO_REVIEW" and [a.code for a in stale.anomalies] == ["MISSING_OUT"]


def test_dismissed_blocking_anomaly_no_longer_blocks() -> None:
    # An OUT without IN (MISSING_IN) sends the day to review until HR dismisses it.
    ps = [punch(1, "OUT", at(TUESDAY, 16, 30))]
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan()),))
    inp = DayInput(
        work_date=TUESDAY,
        tz=TZ,
        resolved=resolve(TUESDAY, ctx),
        punches=tuple(ps),
        rules=Rules(),
        as_of=LATER,
    )
    blocked = compute_day(inp)
    assert blocked.status == "TO_REVIEW"
    keys = frozenset(a.key for a in blocked.anomalies if a.blocking)
    cleared = compute_day(replace(inp, dismissed=keys))
    assert cleared.status == "VALID"
    assert [a.code for a in cleared.anomalies] == [a.code for a in blocked.anomalies]


def test_lateness_is_known_while_present() -> None:
    present = run([punch(1, "IN", at(TUESDAY, 8, 42))], as_of=at(TUESDAY, 10))
    assert present.status == "PRESENT"
    assert (present.late_min, present.late_retained_min) == (12, 12)
    unscheduled = run(
        [punch(1, "IN", at(TUESDAY, 8, 42))],
        ResolverContext(tz=TZ),
        as_of=at(TUESDAY, 10),
    )
    assert unscheduled.late_min == 0
