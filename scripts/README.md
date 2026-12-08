# scripts/

The Python operator scripts now live in the package (0008.17), each in its feature module:

| Was | Now (run with `uv run python -m <module>`) |
|-----|---------------------------------------------|
| `scripts/checkers/*.py` | `handlechecker.modules.checkers.application.<name>` |
| `scripts/claim/*.py` | `handlechecker.modules.claim.application.<name>` |
| `scripts/fragment/fragment_prices.py` | `handlechecker.modules.fragment.application.fragment_prices` |
| `scripts/session/*.py` | `handlechecker.modules.telegram.application.<name>` |
| `scripts/tools/fetch_emoji_packs.py` | `handlechecker.modules.tools.application.fetch_emoji_packs` |

`scripts/monitors/` stays a shell directory: the watchdogs call `hc-names` by command name.
Output folders (outside `scripts/`): `../logs/`, `../results/`, `../reports/`.
