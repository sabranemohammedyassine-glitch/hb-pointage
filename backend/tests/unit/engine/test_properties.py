"""Property tests (SDD §12): invariants of the day calculation for arbitrary days."""

from datetime import time, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from app.engine.calculator import compute_day
from app.engine.resolver import resolve
from app.engine.types import DayInput, DaySpec, ResolverContext, Rules
from tests.unit.engine.helpers import TUESDAY, TZ, assigned, at, plan, punch

LATER = at(TUESDAY, 0) + timedelta(days=5)

specs = st.builds(
    DaySpec,
    working=st.just(True),
    start_time=st.times(min_value=time(0), max_value=time(23, 59)).map(
        lambda t: t.replace(second=0, microsecond=0)
    ),
    end_time=st.times().map(lambda t: t.replace(second=0, microsecond=0)),
    break_mode=st.sampled_from(["NONE", "FIXED", "RULE"]),
    break_minutes=st.integers(0, 90),
    break_min_presence=st.integers(0, 600),
    tol_late_min=st.integers(0, 30),
    tol_early_min=st.integers(0, 30),
    ot_threshold_min=st.integers(0, 60),
)
rules = st.builds(
    Rules,
    overtime_mode=st.sampled_from(["NET_SURPLUS", "AFTER_SCHEDULED_END"]),
    late_mode=st.sampled_from(["FULL", "MINUS_TOLERANCE"]),
    ot_validation=st.sampled_from(["AUTOMATIC", "REQUIRES_VALIDATION"]),
    below_threshold_policy=st.sampled_from(["DROP", "UNTRACKED"]),
    daily_max_normal_min=st.none() | st.integers(0, 720),
)
# Punch offsets in minutes from 04:00 on the work date, covering the next morning too.
offsets = st.lists(st.tuples(st.sampled_from(["IN", "OUT"]), st.integers(0, 26 * 60)), max_size=8)
scheduled = st.booleans()


def _input(spec: DaySpec, r: Rules, raw: list[tuple[str, int]], has_plan: bool) -> DayInput:
    ctx = ResolverContext(tz=TZ, employee=(assigned(plan(spec)),) if has_plan else ())
    start = at(TUESDAY, 4)
    ps = tuple(punch(i, k, start + timedelta(minutes=m)) for i, (k, m) in enumerate(raw))
    return DayInput(TUESDAY, TZ, resolve(TUESDAY, ctx), ps, r, frozenset(), LATER)


@settings(max_examples=400, deadline=None)
@given(specs, rules, offsets, scheduled)
def test_invariants(spec: DaySpec, r: Rules, raw: list[tuple[str, int]], has_plan: bool) -> None:
    inp = _input(spec, r, raw, has_plan)
    res = compute_day(inp)
    assert 0 <= res.break_min <= res.gross_min
    assert res.net_min == res.gross_min - res.break_min
    assert 0 <= res.net_min <= res.gross_min
    assert res.normal_min + res.surplus_net_min == res.net_min
    assert res.ot_candidate_min >= 0 and res.untracked_surplus_min >= 0
    assert sum(res.ot_by_category.values()) == res.ot_candidate_min
    assert res.late_retained_min <= res.late_min and res.early_retained_min <= res.early_min
    if r.daily_max_normal_min is not None:
        assert res.normal_min <= r.daily_max_normal_min
    # BR-25: same input, same output.
    assert compute_day(inp) == res
