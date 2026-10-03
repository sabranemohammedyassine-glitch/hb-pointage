"""Day calculator — DE-ENG-03 (SDD §9.3, BR-01…11, FR-CAL-10). Pure function, no I/O.

`compute_day` is deterministic: the same `DayInput` always gives the same `DayResult`
(BR-25), which is what makes `input_hash` skipping safe.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timedelta

from app.engine.categorizer import categorize
from app.engine.pairing import pair
from app.engine.safety import close_limit, max_close_at
from app.engine.timeutil import minutes_between
from app.engine.types import (
    PUNCH_FLAGS,
    Anomaly,
    DayInput,
    DayKind,
    DayResult,
    DaySpec,
    DayStatus,
    Pair,
    ResolvedDay,
    ValidationStatus,
)


def retained(minutes: int, tolerance: int, mode: str) -> int:
    """BR-01/02: FULL keeps everything past the tolerance; MINUS_TOLERANCE keeps the excess."""
    if minutes <= tolerance:
        return 0
    return minutes if mode == "FULL" else minutes - tolerance


def break_applied(spec: DaySpec, gross: int) -> int:
    """BR-04: FIXED always, RULE only past a minimum presence; never more than gross."""
    if spec.break_mode == "NONE":
        return 0
    if spec.break_mode == "RULE" and gross < (spec.break_min_presence or 0):
        return 0
    return min(spec.break_minutes, gross)


def day_kind(rd: ResolvedDay | None) -> DayKind:
    if rd is not None and rd.kind == "HOLIDAY":
        return "HOLIDAY"
    if rd is not None and rd.kind == "REST":
        return "REST"
    return "WORKDAY"


def _empty_status(rd: ResolvedDay | None, as_of: datetime | None) -> tuple[DayStatus, bool]:
    """Status of a day without punches, and whether it is an absence (SDD §8.1)."""
    if rd is None or rd.kind in ("REST", "HOLIDAY"):
        return "OFF", False
    if rd.kind == "EXCUSED":
        return "EXCUSED", False
    assert rd.expected_out is not None
    if as_of is None or as_of < rd.expected_out:
        return "SCHEDULED", False
    return "ABSENT", True


def _lateness(rd: ResolvedDay | None, actual_in: datetime | None, mode: str) -> tuple[int, int]:
    """BR-01: lateness and retained lateness of a working day."""
    if rd is None or not rd.working or actual_in is None or rd.late_ref is None:
        return 0, 0
    assert rd.spec is not None
    late = max(0, minutes_between(rd.late_ref, actual_in))
    return late, retained(late, rd.spec.tol_late_min, mode)


def compute_day(inp: DayInput) -> DayResult:
    rd, rules = inp.resolved, inp.rules
    kind = day_kind(rd)
    base = DayResult(
        work_date=inp.work_date,
        day_kind=kind,
        status="OFF",
        expected_in=rd.expected_in if rd else None,
        expected_out=rd.expected_out if rd else None,
        target_min=rd.target_min if rd else 0,
    )
    if not inp.punches:
        status, absent = _empty_status(rd, inp.as_of)
        return replace(base, status=status, anomalies=(Anomaly("ABSENT"),) if absent else ())

    pairing = pair(inp.punches, rules.duplicate_window_sec)
    anomalies = list(pairing.anomalies)
    anomalies += [
        Anomaly(code, p.id)
        for p in sorted(inp.punches, key=lambda p: (p.at, p.id))
        for code in p.flags
        if code in PUNCH_FLAGS
    ]
    pairs = pairing.pairs
    firsts = [p.punch_in.at for p in pairs[:1]] + ([pairing.open_in.at] if pairing.open_in else [])
    actual_in = min(firsts) if firsts else None
    actual_out = pairs[-1].punch_out.at if pairs and pairing.open_in is None else None
    gross = sum(minutes_between(p.punch_in.at, p.punch_out.at) for p in pairs)
    base = replace(base, actual_in=actual_in, actual_out=actual_out, gross_min=gross)

    if pairing.open_in is not None:
        deadline = close_limit(pairing.open_in.at, max_close_at(rd), rules.max_shift_minutes)
        if inp.as_of is None or inp.as_of < deadline:
            # Still at work (plan decision 4): nothing to settle yet, except the lateness,
            # which is known at arrival (FR-DSH-01).
            late, late_ret = _lateness(rd, actual_in, rules.late_mode)
            return replace(
                base,
                status="PRESENT",
                late_min=late,
                late_retained_min=late_ret,
                anomalies=tuple(anomalies),
            )
        anomalies.append(Anomaly("MISSING_OUT", pairing.open_in.id))

    return _settle(inp, base, pairs, anomalies)


def _settle(
    inp: DayInput, base: DayResult, pairs: Sequence[Pair], anomalies: list[Anomaly]
) -> DayResult:
    rd, rules = inp.resolved, inp.rules
    gross, actual_in, actual_out = base.gross_min, base.actual_in, base.actual_out
    late = early = after_end = target = 0
    late_ret = early_ret = threshold = 0

    if rd is not None and rd.working:
        assert rd.spec is not None and rd.expected_in is not None and rd.expected_out is not None
        spec = rd.spec
        brk = break_applied(spec, gross)
        net = gross - brk
        target = rd.target_min
        expected_out = rd.expected_out
        if rd.variable and actual_in is not None:
            # VARIABLE: the day ends target + break after the (window-clamped) arrival.
            start = max(actual_in, rd.expected_in)
            if rd.late_ref is not None:
                start = min(start, rd.late_ref)
            expected_out = start + timedelta(minutes=target + (brk or spec.break_minutes))
        late, late_ret = _lateness(rd, actual_in, rules.late_mode)
        if actual_out is not None:
            early = max(0, minutes_between(actual_out, expected_out))
            after_end = max(0, minutes_between(expected_out, actual_out))
        early_ret = retained(early, spec.tol_early_min, rules.late_mode)
        normal, surplus = min(net, target), max(0, net - target)
        # Overtime can never exceed the time actually worked.
        candidate = surplus if rules.overtime_mode == "NET_SURPLUS" else min(after_end, net)
        threshold = spec.ot_threshold_min
        base = replace(base, expected_out=expected_out)
    else:
        brk, net = 0, gross
        if rd is None:
            anomalies.append(Anomaly("NO_SCHEDULE"))
            counted_normal = rules.no_schedule_policy == "NORMAL"
        elif rd.kind == "EXCUSED":
            anomalies.append(Anomaly("WORKED_WHILE_ABSENT"))
            counted_normal = False
        else:  # REST or HOLIDAY (BR-14)
            counted_normal = rules.holiday_work_mode == "WORKED_HOLIDAY"
        normal, surplus = (net, 0) if counted_normal else (0, net)
        candidate = surplus

    if rules.daily_max_normal_min is not None and normal > rules.daily_max_normal_min:
        # BR-07 ceiling: normal time beyond the daily maximum becomes surplus.
        excess = normal - rules.daily_max_normal_min
        normal, surplus = normal - excess, surplus + excess
        if rules.overtime_mode == "NET_SURPLUS" or not (rd and rd.working):
            candidate = surplus

    untracked = 0
    if candidate < threshold:
        untracked = candidate if rules.below_threshold_policy == "UNTRACKED" else 0
        candidate = 0

    by_category = categorize(
        pairs, candidate, inp.work_date, base.day_kind, rules, inp.tz, inp.holidays
    )
    automatic = rules.ot_validation == "AUTOMATIC"
    validation: ValidationStatus = "PENDING" if candidate > 0 and not automatic else "NOT_REQUIRED"
    status: DayStatus = (
        "TO_REVIEW"
        if any(a.blocking and a.key not in inp.dismissed for a in anomalies)
        else "PENDING_VALIDATION"
        if validation == "PENDING"
        else "VALID"
    )
    return replace(
        base,
        status=status,
        late_min=late,
        late_retained_min=late_ret,
        early_min=early,
        early_retained_min=early_ret,
        break_min=brk,
        net_min=net,
        target_min=target,
        normal_min=normal,
        surplus_net_min=surplus,
        after_end_min=after_end,
        ot_candidate_min=candidate,
        untracked_surplus_min=untracked,
        ot_retained_min=candidate if automatic else None,
        ot_by_category=by_category,
        validation_status=validation,
        anomalies=tuple(anomalies),
    )
