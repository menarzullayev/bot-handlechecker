"""Write tests/characterization/scripts_golden.json from the current code. Run before any move."""

import json
import pathlib

from tests.characterization.scripts_scenarios import capture

OUT = pathlib.Path(__file__).with_name("scripts_golden.json")
text = json.dumps(capture(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
OUT.write_text(text, encoding="utf-8")
