from datetime import date, time

from app.engine.resolver import resolve, rotation_index
from app.engine.types import AbsencePeriod, DaySpec, PlanAssignment, ResolverContext, SchedulePlan
from tests.unit.engine.helpers import SIEGE, TUESDAY, TZ, assigned, at, plan

SUNDAY = date(2026, 5, 17)


def test_precedence_absence_exception_employee_team_site() -> None:
    emp, team, site, default = (plan(pid=i) for i in (1, 2, 3, 4))
    full = ResolverContext(
        tz=TZ,
        employee=(assigned(emp),),
        team=(assigned(team),),
        site=(assigned(site),),
        site_default=(assigned(default),),
    )
    assert resolve(TUESDAY, full).schedule_id == 1  # type: ignore[union-attr]
    no_emp = ResolverContext(tz=TZ, team=full.team, site=full.site, site_default=full.site_default)
    assert resolve(TUESDAY, no_emp).source == "TEAM"  # type: ignore[union-attr]
    only_default = ResolverContext(tz=TZ, site_default=full.site_default)
    assert resolve(TUESDAY, only_default).source == "SITE_DEFAULT"  # type: ignore[union-attr]

    training = DaySpec(working=True, start_time=time(9), end_time=time(12))
    with_exc = ResolverContext(tz=TZ, employee=full.employee, exceptions={TUESDAY: training})
    rd = resolve(TUESDAY, with_exc)
    assert rd is not None and rd.source == "EXCEPTION" and rd.target_min == 180

    absent = ResolverContext(
        tz=TZ,
        employee=full.employee,
        exceptions={TUESDAY: training},
        absences=(AbsencePeriod(TUESDAY, TUESDAY, "SICK"),),
    )
    rd = resolve(TUESDAY, absent)
    assert rd is not None and rd.kind == "EXCUSED" and rd.label == "SICK"


def test_no_schedule_and_expired_assignment() -> None:
    assert resolve(TUESDAY, ResolverContext(tz=TZ)) is None
    old = ResolverContext(tz=TZ, employee=(assigned(plan(), date(2026, 1, 1), date(2026, 4, 30)),))
    assert resolve(TUESDAY, old) is None


def test_weekday_off_is_rest_and_holiday_is_not_worked() -> None:
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan()),), holidays={TUESDAY: "1er Mai"})
    rest = resolve(SUNDAY, ctx)
    assert rest is not None and rest.kind == "REST" and rest.expected_in is None
    hol = resolve(TUESDAY, ctx)
    assert hol is not None and hol.kind == "HOLIDAY" and hol.target_min == 0
    assert hol.expected_in == at(TUESDAY, 8, 30)  # kept for punch attachment


def test_exception_can_force_work_on_holiday() -> None:
    ctx = ResolverContext(tz=TZ, exceptions={TUESDAY: SIEGE}, holidays={TUESDAY: "1er Mai"})
    rd = resolve(TUESDAY, ctx)
    assert rd is not None and rd.kind == "WORKING" and rd.target_min == 450


def test_shift_rotation() -> None:
    slots = {
        0: DaySpec(working=True, start_time=time(6), end_time=time(14)),
        1: DaySpec(working=True, start_time=time(14), end_time=time(22)),
        2: DaySpec(working=True, start_time=time(22), end_time=time(6)),
    }
    shift = SchedulePlan(3, 1, "SHIFT", slots, rotation_slots=3, rotation_slot_days=7)
    anchor = date(2026, 5, 4)  # Monday
    ctx = ResolverContext(tz=TZ, employee=(PlanAssignment(shift, date(2026, 1, 1), None, anchor),))
    assert rotation_index(date(2026, 5, 10), anchor, 7, 3) == 0
    assert resolve(TUESDAY, ctx).expected_in == at(TUESDAY, 14)  # type: ignore[union-attr]
    night = resolve(date(2026, 5, 19), ctx)
    assert night is not None and night.expected_out == at(date(2026, 5, 20), 6)
    assert resolve(date(2026, 5, 25), ctx).expected_in == at(date(2026, 5, 25), 6)  # type: ignore[union-attr]


def test_variable_schedule_targets_and_late_reference() -> None:
    flex = DaySpec(
        working=True,
        start_time=time(8),
        end_time=time(18),
        arrival_window_end=time(10),
        target_minutes=450,
        break_minutes=60,
    )
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan(flex, "VARIABLE")),))
    rd = resolve(TUESDAY, ctx)
    assert rd is not None and rd.variable and rd.target_min == 450
    assert rd.late_ref == at(TUESDAY, 10)


def test_break_mode_none_keeps_full_target() -> None:
    spec = DaySpec(
        working=True, start_time=time(8), end_time=time(12), break_mode="NONE", break_minutes=30
    )
    rd = resolve(TUESDAY, ResolverContext(tz=TZ, employee=(assigned(plan(spec)),)))
    assert rd is not None and rd.target_min == 240
