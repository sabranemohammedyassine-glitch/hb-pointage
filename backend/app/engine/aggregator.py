"""Weekly and monthly totals — DE-ENG-05 (FR-CAL-09, BR-15). Pure function, no I/O.

Weeks are ISO weeks (Monday to Sunday) and months are calendar months, both keyed by the
work date. Totals are compared with the legal bases (44 h a week, 191 h a month by
default); the excess is reported, never written back into the days, so each day stays
independently reproducible (BR-25).
"""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.engine.types import DayResult, Rules


@dataclass(frozen=True)
class PeriodTotals:
    key: str
    start: date
    end: date
    base_min: int
    worked_days: int = 0
    absent_days: int = 0
    excused_days: int = 0
    net_min: int = 0
    normal_min: int = 0
    ot_candidate_min: int = 0
    ot_retained_min: int = 0
    late_retained_min: int = 0
    early_retained_min: int = 0
    ot_by_category: Mapping[str, int] = field(default_factory=dict)

    @property
    def over_base_min(self) -> int:
        """Worked time beyond the legal base for the period."""
        return max(0, self.net_min - self.base_min)


@dataclass(frozen=True)
class Totals:
    weeks: tuple[PeriodTotals, ...]
    months: tuple[PeriodTotals, ...]


def _week(day: date) -> tuple[str, date, date]:
    year, week, _ = day.isocalendar()
    start = day - timedelta(days=day.isoweekday() - 1)
    return f"{year}-W{week:02d}", start, start + timedelta(days=6)


def _month(day: date) -> tuple[str, date, date]:
    start = day.replace(day=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return f"{day.year}-{day.month:02d}", start, end


def _sum(key: str, start: date, end: date, base: int, days: Iterable[DayResult]) -> PeriodTotals:
    days = list(days)
    categories: Counter[str] = Counter()
    for d in days:
        categories.update(d.ot_by_category)
    return PeriodTotals(
        key=key,
        start=start,
        end=end,
        base_min=base,
        worked_days=sum(1 for d in days if d.gross_min > 0),
        absent_days=sum(1 for d in days if d.status == "ABSENT"),
        excused_days=sum(1 for d in days if d.status == "EXCUSED"),
        net_min=sum(d.net_min for d in days),
        normal_min=sum(d.normal_min for d in days),
        ot_candidate_min=sum(d.ot_candidate_min for d in days),
        ot_retained_min=sum(d.ot_retained_min or 0 for d in days),
        late_retained_min=sum(d.late_retained_min for d in days),
        early_retained_min=sum(d.early_retained_min for d in days),
        ot_by_category=dict(sorted(categories.items())),
    )


def _group(
    days: Sequence[DayResult], period: Callable[[date], tuple[str, date, date]], base: int
) -> tuple[PeriodTotals, ...]:
    groups: dict[tuple[str, date, date], list[DayResult]] = {}
    for d in sorted(days, key=lambda d: d.work_date):
        groups.setdefault(period(d.work_date), []).append(d)
    return tuple(_sum(k, s, e, base, ds) for (k, s, e), ds in groups.items())


def aggregate(days: Sequence[DayResult], rules: Rules) -> Totals:
    return Totals(
        weeks=_group(days, _week, rules.weekly_base_min),
        months=_group(days, _month, rules.monthly_base_min),
    )
