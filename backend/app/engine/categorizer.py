"""Overtime categorizer — DE-ENG-04 (SDD §9.3.2, BR-13). Pure function, no I/O.

The overtime minutes are the last `candidate` worked minutes, counted back from the last
OUT (in AFTER_SCHEDULED_END mode these are the minutes after the expected end). Each
minute gets a band — NIGHT inside [night_start, night_end), which may wrap midnight, else
DAY — and a day kind: the resolved kind of the work date for minutes on that date; for
minutes spilling onto the next date, HOLIDAY if it is a holiday, REST on the weekly rest
day, else WORKDAY.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date, time
from zoneinfo import ZoneInfo

from app.engine.timeutil import minutes_of
from app.engine.types import Band, Category, DayKind, Pair, Rules


def in_band(t: time, start: time, end: time) -> bool:
    if start <= end:
        return start <= t < end
    return t >= start or t < end


def categorize(
    pairs: Sequence[Pair],
    candidate_min: int,
    work_date: date,
    day_kind: DayKind,
    rules: Rules,
    tz: str,
    holidays: frozenset[date],
) -> Mapping[str, int]:
    if candidate_min <= 0:
        return {}
    zone = ZoneInfo(tz)
    worked = list(minutes_of((p.punch_in.at, p.punch_out.at) for p in pairs))
    by_slot: Counter[tuple[DayKind, Band]] = Counter()
    for minute in worked[-candidate_min:]:
        local = minute.astimezone(zone)
        band: Band = "NIGHT" if in_band(local.time(), rules.night_start, rules.night_end) else "DAY"
        by_slot[(_kind_of(local.date(), work_date, day_kind, rules, holidays), band)] += 1
    codes = {(c.day_kind, c.band): c for c in rules.categories}
    result: dict[str, int] = {}
    for (kind, band), minutes in by_slot.items():
        category: Category | None = codes.get((kind, band))
        code = category.code if category else f"{kind}_{band}"
        result[code] = result.get(code, 0) + minutes
    return result


def _kind_of(
    day: date, work_date: date, work_kind: DayKind, rules: Rules, holidays: frozenset[date]
) -> DayKind:
    if day == work_date:
        return work_kind
    if day in holidays:
        return "HOLIDAY"
    return "REST" if day.isoweekday() == rules.rest_weekday else "WORKDAY"


def scale_categories(by_category: Mapping[str, int], retained_min: int) -> dict[str, int]:
    """Spreads the retained overtime over the candidate categories (FR-VAL-02/05).

    Used when a validator keeps fewer minutes than the candidate: each category keeps its
    share, rounded down, and the remaining minutes go to the largest remainders (ties by
    category code), so the result always sums to `retained_min`.
    """
    total = sum(by_category.values())
    if retained_min <= 0 or total <= 0:
        return {}
    if retained_min >= total:
        return dict(by_category)
    shares = {code: minutes * retained_min for code, minutes in by_category.items()}
    result = {code: share // total for code, share in shares.items()}
    left = retained_min - sum(result.values())
    order = sorted(shares, key=lambda code: (-(shares[code] % total), code))
    for code in order[:left]:
        result[code] += 1
    return {code: minutes for code, minutes in result.items() if minutes > 0}
