from datetime import time, timedelta
from decimal import Decimal

from app.engine.categorizer import categorize, in_band, scale_categories
from app.engine.types import Category, Pair, Rules
from tests.unit.engine.helpers import TUESDAY, TZ, at, punch


def _pairs(*spans: tuple[object, object]) -> list[Pair]:
    return [
        Pair(punch(2 * i, "IN", s), punch(2 * i + 1, "OUT", e))  # type: ignore[arg-type]
        for i, (s, e) in enumerate(spans)
    ]


def test_in_band_wraps_midnight() -> None:
    assert in_band(time(23), time(21), time(6)) and in_band(time(5, 59), time(21), time(6))
    assert not in_band(time(6), time(21), time(6))
    assert in_band(time(13), time(12), time(14)) and not in_band(time(14), time(12), time(14))


def test_minutes_counted_back_across_pairs() -> None:
    pairs = _pairs((at(TUESDAY, 8), at(TUESDAY, 12)), (at(TUESDAY, 20), at(TUESDAY, 21, 30)))
    got = categorize(pairs, 120, TUESDAY, "WORKDAY", Rules(), TZ, frozenset())
    assert dict(got) == {"WORKDAY_DAY": 90, "WORKDAY_NIGHT": 30}


def test_next_day_minutes_use_their_own_kind() -> None:
    wed = TUESDAY + timedelta(days=1)
    pairs = _pairs((at(TUESDAY, 22), at(wed, 8)))
    got = categorize(pairs, 180, TUESDAY, "WORKDAY", Rules(), TZ, frozenset({wed}))
    assert dict(got) == {"HOLIDAY_NIGHT": 60, "HOLIDAY_DAY": 120}
    sunday = TUESDAY + timedelta(days=5)
    pairs = _pairs((at(sunday - timedelta(days=1), 22), at(sunday, 2)))
    got = categorize(pairs, 60, sunday - timedelta(days=1), "WORKDAY", Rules(), TZ, frozenset())
    assert dict(got) == {"REST_NIGHT": 60}


def test_unknown_category_falls_back_to_kind_band_code() -> None:
    rules = Rules(categories=(Category("HS", "WORKDAY", "DAY", Decimal(25)),))
    pairs = _pairs((at(TUESDAY, 8), at(TUESDAY, 22)))
    got = categorize(pairs, 120, TUESDAY, "WORKDAY", rules, TZ, frozenset())
    assert dict(got) == {"HS": 60, "WORKDAY_NIGHT": 60}
    assert categorize(pairs, 0, TUESDAY, "WORKDAY", rules, TZ, frozenset()) == {}


def test_scale_categories_keeps_the_total_and_the_shares() -> None:
    by_cat = {"WORKDAY_DAY": 40, "WORKDAY_NIGHT": 26}
    scaled = scale_categories(by_cat, 45)
    assert sum(scaled.values()) == 45
    assert scaled == {"WORKDAY_DAY": 27, "WORKDAY_NIGHT": 18}


def test_scale_categories_edges() -> None:
    by_cat = {"A": 10, "B": 10}
    assert scale_categories(by_cat, 0) == {}
    assert scale_categories({}, 10) == {}
    assert scale_categories(by_cat, 20) == by_cat
    assert scale_categories(by_cat, 30) == by_cat  # never more than the candidate
    assert scale_categories(by_cat, 1) == {"A": 1}  # tie on remainder: by code
