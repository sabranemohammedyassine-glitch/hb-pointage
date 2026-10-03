"""Effective punches — DE-DB-04 (SDD §5.5, FR-ANO-04). Pure function, no I/O.

Raw punches are never modified. Corrections are applied over them, in the order they were
made: a dropped punch leaves the list, an adjusted one takes its new time (and type). The
result is what the engine pairs and calculates.
"""

from collections.abc import Iterable, Sequence
from dataclasses import replace

from app.engine.types import CorrectionOp, EnginePunch


def effective_punches(
    raw: Sequence[EnginePunch], corrections: Iterable[CorrectionOp]
) -> list[EnginePunch]:
    by_id = {p.id: p for p in raw}
    dropped: set[int] = set()
    for op in corrections:
        current = by_id.get(op.punch_id)
        if current is None:
            continue
        if op.action == "DROP":
            dropped.add(op.punch_id)
            continue
        assert op.at is not None
        by_id[op.punch_id] = replace(
            current, at=op.at, punch_type=op.punch_type or current.punch_type
        )
    kept = (p for pid, p in by_id.items() if pid not in dropped)
    return sorted(kept, key=lambda p: (p.at, p.id))
