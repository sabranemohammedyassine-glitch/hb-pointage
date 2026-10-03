from app.engine.corrections import effective_punches
from app.engine.types import CorrectionOp
from tests.unit.engine.helpers import TUESDAY, at, punch

IN = punch(1, "IN", at(TUESDAY, 8, 30))
OUT = punch(2, "OUT", at(TUESDAY, 12))


def test_no_corrections_keeps_raw_order() -> None:
    assert effective_punches([OUT, IN], []) == [IN, OUT]


def test_drop_removes_the_punch() -> None:
    assert effective_punches([IN, OUT], [CorrectionOp(2, "DROP")]) == [IN]


def test_adjust_moves_the_punch_and_can_change_its_type() -> None:
    moved = effective_punches([IN, OUT], [CorrectionOp(2, "ADJUST", at(TUESDAY, 17))])
    assert moved[1].at == at(TUESDAY, 17) and moved[1].punch_type == "OUT"
    retyped = effective_punches([IN], [CorrectionOp(1, "ADJUST", at(TUESDAY, 7), "OUT")])
    assert retyped[0].punch_type == "OUT"


def test_later_corrections_win_and_a_drop_is_final() -> None:
    ops = [
        CorrectionOp(2, "ADJUST", at(TUESDAY, 16)),
        CorrectionOp(2, "ADJUST", at(TUESDAY, 17)),
    ]
    assert effective_punches([IN, OUT], ops)[1].at == at(TUESDAY, 17)
    ops.append(CorrectionOp(2, "DROP"))
    ops.append(CorrectionOp(2, "ADJUST", at(TUESDAY, 18)))
    assert effective_punches([IN, OUT], ops) == [IN]


def test_correction_of_an_unknown_punch_is_ignored() -> None:
    # Corrections of punches attached to another day are loaded but do not apply here.
    assert effective_punches([IN], [CorrectionOp(99, "DROP")]) == [IN]


def test_adjust_reorders_the_list() -> None:
    ops = [
        CorrectionOp(1, "ADJUST", at(TUESDAY, 13), "OUT"),
        CorrectionOp(2, "ADJUST", at(TUESDAY, 9), "IN"),
    ]
    assert [p.id for p in effective_punches([IN, OUT], ops)] == [2, 1]
