"""Coherence check at ingest — BR-20…23 (SDD §7.1). Pure function, no I/O.

The engine re-pairs every punch of a day on each recalculation (`pairing.pair`); this
check only decides, when a punch arrives, whether it is a duplicate that must not be
stored, and which sequence flags to show the employee right away.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from app.engine.types import EnginePunch, PunchType


@dataclass(frozen=True)
class Verdict:
    kind: Literal["ACCEPT", "DUPLICATE"]
    flags: tuple[str, ...] = ()
    duplicate_of: int | None = None


def coherence(
    previous: EnginePunch | None,
    punch_type: PunchType,
    at: datetime,
    duplicate_window_sec: int,
    max_shift_minutes: int,
) -> Verdict:
    """`previous` is the employee's latest stored punch at or before `at`.

    - same type inside the debounce window → DUPLICATE of it (BR-21, FR-PNT-09);
    - IN while an IN opened less than a max shift ago → INCOHERENT_SEQUENCE (BR-21);
    - OUT without an open IN → MISSING_IN (BR-22).
    """
    if (
        previous is not None
        and previous.punch_type == punch_type
        and abs((at - previous.at).total_seconds()) <= duplicate_window_sec
    ):
        return Verdict("DUPLICATE", duplicate_of=previous.id)
    open_in = (
        previous is not None
        and previous.punch_type == "IN"
        and at - previous.at < timedelta(minutes=max_shift_minutes)
    )
    if punch_type == "IN" and open_in:
        return Verdict("ACCEPT", ("INCOHERENT_SEQUENCE",))
    if punch_type == "OUT" and not open_in:
        return Verdict("ACCEPT", ("MISSING_IN",))
    return Verdict("ACCEPT")
