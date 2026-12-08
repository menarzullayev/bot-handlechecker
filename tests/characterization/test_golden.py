"""Pure-function behaviour must match the golden record captured before the L3 move (0008.17).

One test per scenario, so a broken scenario is named in the failure.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.characterization.scenarios import capture

GOLDEN = Path(__file__).with_name("golden.json")
EXPECTED: dict[str, Any] = json.loads(GOLDEN.read_text(encoding="utf-8"))


@pytest.mark.parametrize("scenario", sorted(EXPECTED))
def test_scenario_matches_golden(scenario: str) -> None:
    actual = json.loads(json.dumps(capture(), ensure_ascii=False, sort_keys=True))
    assert actual[scenario] == EXPECTED[scenario]
