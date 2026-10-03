from app.engine.pairing import pair
from tests.unit.engine.helpers import TUESDAY, at, punch


def codes(result: object) -> list[tuple[str, int | None]]:
    return [(a.code, a.punch_id) for a in result.anomalies]  # type: ignore[attr-defined]


def test_simple_and_multiple_pairs() -> None:
    r = pair(
        [
            punch(3, "IN", at(TUESDAY, 13)),
            punch(1, "IN", at(TUESDAY, 8)),
            punch(2, "OUT", at(TUESDAY, 12)),
            punch(4, "OUT", at(TUESDAY, 17)),
        ],
        120,
    )
    assert [(p.punch_in.id, p.punch_out.id) for p in r.pairs] == [(1, 2), (3, 4)]
    assert not r.anomalies and r.open_in is None


def test_duplicate_in_and_out_are_ignored() -> None:
    r = pair(
        [
            punch(1, "IN", at(TUESDAY, 8, 0)),
            punch(2, "IN", at(TUESDAY, 8, 1)),
            punch(3, "OUT", at(TUESDAY, 17, 0)),
            punch(4, "OUT", at(TUESDAY, 17, 2)),
        ],
        120,
    )
    assert [(p.punch_in.id, p.punch_out.id) for p in r.pairs] == [(1, 3)]
    assert codes(r) == [("DUPLICATE", 2), ("DUPLICATE", 4)]


def test_second_in_outside_window_is_incoherent() -> None:
    r = pair([punch(1, "IN", at(TUESDAY, 8)), punch(2, "IN", at(TUESDAY, 9))], 120)
    assert codes(r) == [("MISSING_OUT", 1), ("INCOHERENT_SEQUENCE", 2)]
    assert r.open_in is not None and r.open_in.id == 2 and not r.pairs


def test_out_without_in() -> None:
    r = pair([punch(1, "OUT", at(TUESDAY, 17))], 120)
    assert codes(r) == [("MISSING_IN", 1)] and not r.pairs


def test_trailing_in_is_open() -> None:
    r = pair([punch(1, "IN", at(TUESDAY, 8))], 120)
    assert r.open_in is not None and not r.anomalies
