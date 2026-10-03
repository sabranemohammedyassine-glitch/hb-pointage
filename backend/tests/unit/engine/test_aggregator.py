from datetime import date, timedelta

from app.engine.aggregator import aggregate
from app.engine.types import DayResult, Rules


def day(d: date, net: int, ot: int = 0, status: str = "VALID") -> DayResult:
    return DayResult(
        work_date=d,
        day_kind="WORKDAY",
        status=status,  # type: ignore[arg-type]
        gross_min=net,
        net_min=net,
        normal_min=net - ot,
        ot_candidate_min=ot,
        ot_retained_min=ot or None,
        ot_by_category={"WORKDAY_DAY": ot} if ot else {},
    )


def test_iso_weeks_and_months_against_bases() -> None:
    monday = date(2026, 4, 27)  # ISO week 18, spans April and May
    days = [day(monday + timedelta(days=i), 540, 60) for i in range(5)]
    days.append(day(monday + timedelta(days=7), 0, status="ABSENT"))
    totals = aggregate(days, Rules())
    week18, week19 = totals.weeks
    assert (week18.key, week18.start, week18.end) == ("2026-W18", monday, date(2026, 5, 3))
    assert week18.net_min == 2700 and week18.over_base_min == 60  # 45 h against 44 h
    assert week18.ot_by_category == {"WORKDAY_DAY": 300} and week18.ot_retained_min == 300
    assert week19.absent_days == 1 and week19.worked_days == 0
    april, may = totals.months
    assert (april.key, april.end, april.worked_days) == ("2026-04", date(2026, 4, 30), 4)
    assert (may.key, may.worked_days, may.absent_days) == ("2026-05", 1, 1)
    assert may.over_base_min == 0


def test_empty() -> None:
    assert aggregate([], Rules()).weeks == ()
