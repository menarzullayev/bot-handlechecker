"""Pure-function behaviour must match the golden record captured before the L3 move (0008.17)."""

import json
from pathlib import Path

from tests.characterization.scenarios import capture

GOLDEN = Path(__file__).with_name("golden.json")


def test_pure_behaviour_matches_golden() -> None:
    expected = json.loads(GOLDEN.read_text(encoding="utf-8"))
    actual = json.loads(json.dumps(capture(), ensure_ascii=False, sort_keys=True))
    assert actual == expected
