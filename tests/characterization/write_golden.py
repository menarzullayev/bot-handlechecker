"""Write tests/characterization/golden.json from the current code. Run before any move (0008.17)."""

import json
import pathlib

from tests.characterization.scenarios import capture

OUT = pathlib.Path(__file__).with_name("golden.json")
text = json.dumps(capture(), ensure_ascii=False, indent=1, sort_keys=True) + "\n"
OUT.write_text(text, encoding="utf-8")
