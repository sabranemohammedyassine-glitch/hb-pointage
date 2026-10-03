"""Coherence at ingest (BR-20…23): T09."""

from datetime import timedelta

from app.engine.ingest import coherence
from tests.unit.engine.helpers import TUESDAY, at, punch


def test_first_in_and_matching_out_are_accepted() -> None:
    assert coherence(None, "IN", at(TUESDAY, 8), 120, 960).flags == ()
    prev = punch(1, "IN", at(TUESDAY, 8))
    v = coherence(prev, "OUT", at(TUESDAY, 17), 120, 960)
    assert v.kind == "ACCEPT" and v.flags == ()


def test_same_type_in_debounce_window_is_duplicate() -> None:
    prev = punch(7, "IN", at(TUESDAY, 8, 0))
    v = coherence(prev, "IN", at(TUESDAY, 8, 2), 120, 960)
    assert v.kind == "DUPLICATE" and v.duplicate_of == 7
    out = punch(8, "OUT", at(TUESDAY, 17, 0))
    assert coherence(out, "OUT", at(TUESDAY, 17, 1), 120, 960).kind == "DUPLICATE"


def test_second_in_outside_window_is_incoherent() -> None:
    prev = punch(1, "IN", at(TUESDAY, 8))
    v = coherence(prev, "IN", at(TUESDAY, 9), 120, 960)
    assert v.kind == "ACCEPT" and v.flags == ("INCOHERENT_SEQUENCE",)


def test_in_after_a_stale_in_is_a_new_day() -> None:
    prev = punch(1, "IN", at(TUESDAY, 8))
    assert coherence(prev, "IN", at(TUESDAY, 8) + timedelta(hours=17), 120, 960).flags == ()


def test_out_without_open_in_is_missing_in() -> None:
    assert coherence(None, "OUT", at(TUESDAY, 17), 120, 960).flags == ("MISSING_IN",)
    prev = punch(2, "OUT", at(TUESDAY, 12))
    assert coherence(prev, "OUT", at(TUESDAY, 17), 120, 960).flags == ("MISSING_IN",)
