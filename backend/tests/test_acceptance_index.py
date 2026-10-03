"""Every acceptance test T01 to T21 (SRS §8.2) has at least one automated test named
`test_tNN_*` (SDP §5.2). T06 (grace delay) runs on the Android side."""

import re
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ANDROID_TESTS = TESTS.parents[1] / "android/app/src/test/java/ma/hbpremium/pointage"
ANDROID_T06 = ANDROID_TESTS / "autoexit/GraceSamplerTest.kt"


def _covered() -> set[int]:
    pattern = re.compile(r"^def test_t(\d\d)_", re.MULTILINE)
    found: set[int] = set()
    for path in TESTS.rglob("test_*.py"):
        found.update(int(n) for n in pattern.findall(path.read_text(encoding="utf-8")))
    return found


def test_every_acceptance_test_is_automated() -> None:
    missing = {n for n in range(1, 22) if n != 6} - _covered()
    assert not missing, f"No test_tNN_* for: {sorted(missing)}"


def test_t06_is_covered_by_the_android_unit_test() -> None:
    assert ANDROID_T06.is_file()
    assert "T06" in ANDROID_T06.read_text(encoding="utf-8")
