"""BR-24 event-time estimation (SDD §9.7): T14, T15."""

from datetime import timedelta

from app.engine.eventtime import SyncClock, estimate
from tests.unit.engine.helpers import TUESDAY, at

RECEIVED = at(TUESDAY, 12)
H = 3_600_000  # one hour in ms


def test_online_uses_reception_time() -> None:
    r = estimate(RECEIVED, RECEIVED - timedelta(seconds=30), 1_000, 1, None, 300, 72)
    assert r.at == RECEIVED and r.flags == ()


def test_online_clock_off_by_20_min_is_flagged_t15() -> None:
    r = estimate(RECEIVED, RECEIVED + timedelta(minutes=20), 1_000, 1, None, 300, 72)
    assert r.at == RECEIVED and r.flags == ("CLOCK_DRIFT",)


def test_offline_same_boot_uses_monotonic_delta_t14() -> None:
    punch_mono = 10 * H
    sync = SyncClock(mono_ms=punch_mono + 3 * H, boot_count=4)
    device_time = RECEIVED - timedelta(hours=3)
    r = estimate(RECEIVED, device_time, punch_mono, 4, sync, 300, 72)
    assert r.at == RECEIVED - timedelta(hours=3) and r.flags == ()


def test_offline_monotonic_wins_over_a_wrong_phone_clock() -> None:
    sync = SyncClock(mono_ms=5 * H, boot_count=4)
    r = estimate(RECEIVED, RECEIVED + timedelta(days=1), 4 * H, 4, sync, 300, 72)
    assert r.at == RECEIVED - timedelta(hours=1) and r.flags == ("CLOCK_DRIFT",)


def test_reboot_falls_back_to_device_time_corrected_by_drift() -> None:
    # The phone is 10 min fast: its clock read received_at + 10 min at sync time.
    sync = SyncClock(mono_ms=1_000, boot_count=5, device_time=RECEIVED + timedelta(minutes=10))
    device_time = RECEIVED - timedelta(hours=2) + timedelta(minutes=10)
    r = estimate(RECEIVED, device_time, 9 * H, 4, sync, 300, 72)
    assert r.at == RECEIVED - timedelta(hours=2)
    assert r.flags == ("CLOCK_DRIFT",)


def test_fallback_without_sync_device_time_and_never_in_the_future() -> None:
    sync = SyncClock(mono_ms=1_000, boot_count=None)
    r = estimate(RECEIVED, RECEIVED + timedelta(hours=1), None, None, sync, 300, 72)
    assert r.at == RECEIVED and r.flags == ("CLOCK_DRIFT",)


def test_late_sync_is_flagged() -> None:
    sync = SyncClock(mono_ms=80 * H, boot_count=1)
    r = estimate(RECEIVED, RECEIVED - timedelta(hours=79), H, 1, sync, 300, 72)
    assert r.at == RECEIVED - timedelta(hours=79)
    assert r.flags == ("OFFLINE_LATE_SYNC",)
