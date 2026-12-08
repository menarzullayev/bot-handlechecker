"""Write tests/characterization/cli_golden.json from the current code. Run before any move."""

import json
import pathlib
import tempfile

from tests.characterization.cli_scenarios import capture

OUT = pathlib.Path(__file__).with_name("cli_golden.json")
with tempfile.TemporaryDirectory() as tmp:
    data = capture(pathlib.Path(tmp))
OUT.write_text(
    json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
)
