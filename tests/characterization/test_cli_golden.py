"""CLI help screens and file helpers must match the golden record before the L3 move (0008.17)."""

import json
import tempfile
from pathlib import Path
from typing import Any

import pytest

from tests.characterization.cli_scenarios import capture

GOLDEN = Path(__file__).with_name("cli_golden.json")
EXPECTED: dict[str, Any] = json.loads(GOLDEN.read_text(encoding="utf-8"))


def _flatten(data: dict[str, Any]) -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for section, value in data.items():
        if isinstance(value, dict) and section != "help":
            for key, item in value.items():
                flat[f"{section}.{key}"] = item
        elif section == "help":
            for key, item in value.items():
                flat[f"help: {key}"] = item
    return flat


@pytest.fixture(scope="module")
def actual() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        return _flatten(json.loads(json.dumps(capture(Path(tmp)), ensure_ascii=False)))


@pytest.mark.parametrize("case", sorted(_flatten(EXPECTED)))
def test_cli_case_matches_golden(case: str, actual: dict[str, Any]) -> None:
    assert actual[case] == _flatten(EXPECTED)[case]
