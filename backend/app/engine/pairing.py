"""IN/OUT pairing — DE-ENG-02 (SDD §9.2, BR-20…23). Pure function, no I/O.

Corrections to the SDD pseudocode (sprint 2 plan, decision 3): gaps use total seconds;
a second IN inside the debounce window is a DUPLICATE and is ignored; outside it, the
open IN is flagged MISSING_OUT and the new IN is flagged INCOHERENT_SEQUENCE and opens a
new pair; an OUT without an open IN is MISSING_IN (or a DUPLICATE of the previous OUT).
A trailing IN is returned as `open_in`: the caller decides if the day is still running.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.engine.types import Anomaly, EnginePunch, Pair


@dataclass(frozen=True)
class Pairing:
    pairs: tuple[Pair, ...]
    anomalies: tuple[Anomaly, ...]
    open_in: EnginePunch | None


def _within(a: EnginePunch, b: EnginePunch, window_sec: int) -> bool:
    return abs((b.at - a.at).total_seconds()) <= window_sec


def pair(punches: Sequence[EnginePunch], duplicate_window_sec: int) -> Pairing:
    pairs: list[Pair] = []
    anomalies: list[Anomaly] = []
    open_in: EnginePunch | None = None
    last_out: EnginePunch | None = None
    for p in sorted(punches, key=lambda p: (p.at, p.id)):
        if p.punch_type == "IN":
            if open_in is None:
                open_in = p
            elif _within(open_in, p, duplicate_window_sec):
                anomalies.append(Anomaly("DUPLICATE", p.id))
            else:
                anomalies.append(Anomaly("MISSING_OUT", open_in.id))
                anomalies.append(Anomaly("INCOHERENT_SEQUENCE", p.id))
                open_in = p
        elif open_in is not None:
            pairs.append(Pair(open_in, p))
            open_in, last_out = None, p
        elif last_out is not None and _within(last_out, p, duplicate_window_sec):
            anomalies.append(Anomaly("DUPLICATE", p.id))
        else:
            anomalies.append(Anomaly("MISSING_IN", p.id))
    return Pairing(tuple(pairs), tuple(anomalies), open_in)
