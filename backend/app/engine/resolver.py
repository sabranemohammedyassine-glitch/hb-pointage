"""Schedule resolver — DE-ENG-01 (SDD §9.1). Pure function, no I/O.

Precedence (FR-PLN-05): absence > date exception > employee assignment > team assignment
> site assignment > site default schedule. Nothing applicable → None (NO_SCHEDULE).
"""

from dataclasses import replace
from datetime import date

from app.engine.timeutil import local_combine, minutes_between, shift_bounds
from app.engine.types import (
    DaySpec,
    PlanAssignment,
    ResolvedDay,
    ResolvedKind,
    ResolverContext,
    SchedulePlan,
    Source,
)

REST_SPEC = DaySpec(working=False)


def rotation_index(day: date, anchor: date, slot_days: int, slots: int) -> int:
    """SHIFT slot in force on `day`; slot 0 starts on the anchor date."""
    return ((day - anchor).days // slot_days) % slots


def pick_day(assignment: PlanAssignment, day: date) -> DaySpec:
    plan = assignment.plan
    if plan.schedule_type == "SHIFT":
        assert plan.rotation_slots and plan.rotation_slot_days
        anchor = assignment.rotation_anchor or assignment.valid_from
        key = rotation_index(day, anchor, plan.rotation_slot_days, plan.rotation_slots)
    else:
        key = day.isoweekday()
    return plan.days.get(key, REST_SPEC)


def build(
    day: date,
    spec: DaySpec,
    source: Source,
    plan: SchedulePlan | None,
    tz: str,
    holiday: str | None,
) -> ResolvedDay:
    base = ResolvedDay(
        work_date=day,
        kind="REST",
        source=source,
        tz=tz,
        schedule_id=plan.id if plan else None,
        schedule_version=plan.version if plan else None,
        spec=spec,
        label=holiday,
    )
    if not spec.working:
        return replace(base, kind="HOLIDAY" if holiday else "REST")
    assert spec.start_time is not None and spec.end_time is not None
    expected_in, expected_out = shift_bounds(day, spec.start_time, spec.end_time, tz)
    variable = plan is not None and plan.schedule_type == "VARIABLE"
    planned_break = 0 if spec.break_mode == "NONE" else spec.break_minutes
    if variable:
        assert spec.arrival_window_end is not None and spec.target_minutes is not None
        late_ref = local_combine(day, spec.arrival_window_end, tz)
        target = spec.target_minutes
    else:
        late_ref = expected_in
        target = minutes_between(expected_in, expected_out) - planned_break
    # A public holiday is not worked unless a date exception says so (plan decision 5);
    # the expected hours are kept so that punches still attach to the right day.
    kind: ResolvedKind = "HOLIDAY" if holiday and source != "EXCEPTION" else "WORKING"
    return replace(
        base,
        kind=kind,
        expected_in=expected_in,
        expected_out=expected_out,
        late_ref=late_ref,
        variable=variable,
        target_min=max(0, target) if kind == "WORKING" else 0,
    )


def resolve(day: date, ctx: ResolverContext) -> ResolvedDay | None:
    holiday = ctx.holidays.get(day)
    for absence in ctx.absences:
        if absence.date_from <= day <= absence.date_to:
            return ResolvedDay(
                work_date=day,
                kind="EXCUSED",
                source="ABSENCE",
                tz=ctx.tz,
                label=absence.absence_type,
            )
    exception = ctx.exceptions.get(day)
    if exception is not None:
        return build(day, exception, "EXCEPTION", None, ctx.tz, holiday)
    levels: tuple[tuple[Source, tuple[PlanAssignment, ...]], ...] = (
        ("EMPLOYEE", ctx.employee),
        ("TEAM", ctx.team),
        ("SITE", ctx.site),
        ("SITE_DEFAULT", ctx.site_default),
    )
    for source, assignments in levels:
        for assignment in assignments:
            if assignment.covers(day):
                spec = pick_day(assignment, day)
                return build(day, spec, source, assignment.plan, ctx.tz, holiday)
    return None
