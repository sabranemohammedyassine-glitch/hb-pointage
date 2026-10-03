"""Event-time estimation — BR-24 (SDD §9.7). Pure function, no I/O.

Server time is authoritative. An online punch happens when it is received. An offline
punch is placed by the monotonic clock delta between the punch and the sync, when the
phone has not rebooted in between; otherwise the device time is corrected by the drift
measured at sync time.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class SyncClock:
    """The phone's clocks at the moment it sent the batch (FR-SYN-04)."""

    mono_ms: int
    boot_count: int | None
    device_time: datetime | None = None


@dataclass(frozen=True)
class EventTime:
    at: datetime
    flags: tuple[str, ...] = ()


def estimate(
    received_at: datetime,
    device_time: datetime,
    mono_ms: int | None,
    boot_count: int | None,
    sync: SyncClock | None,
    drift_threshold_sec: int,
    max_age_h: int,
) -> EventTime:
    """Returns the authoritative instant and the anomaly flags it raises.

    - online (`sync is None`): the reception time;
    - offline, same boot and a monotonic clock that moved forward:
      `received_at - (sync.mono_ms - mono_ms)`;
    - otherwise the device time shifted by the drift measured at sync, or the raw device
      time when the phone did not report it. Both are flagged CLOCK_DRIFT (the order of
      events can no longer be trusted), as is any device time off by more than the
      threshold. An offline punch older than `max_age_h` is flagged OFFLINE_LATE_SYNC.
    """
    flags: list[str] = []
    if sync is None:
        at = received_at
    elif (
        mono_ms is not None
        and boot_count is not None
        and boot_count == sync.boot_count
        and sync.mono_ms >= mono_ms
    ):
        at = received_at - timedelta(milliseconds=sync.mono_ms - mono_ms)
    else:
        drift = received_at - sync.device_time if sync.device_time is not None else timedelta()
        at = min(device_time + drift, received_at)
        flags.append("CLOCK_DRIFT")
    if "CLOCK_DRIFT" not in flags and abs((device_time - at).total_seconds()) > drift_threshold_sec:
        flags.append("CLOCK_DRIFT")
    if sync is not None and received_at - at > timedelta(hours=max_age_h):
        flags.append("OFFLINE_LATE_SYNC")
    return EventTime(at, tuple(flags))
