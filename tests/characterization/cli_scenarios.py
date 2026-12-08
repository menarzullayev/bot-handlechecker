"""CLI characterization (0008.17): help screens and file helpers of the live command-line tools.

Network, Telegram and MTProto calls are never made here: only `--help` (argparse exits before any
work) and helpers that read or write local files, which are run on temporary files.
"""

from __future__ import annotations

import contextlib
import importlib
import io
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import Column, String, Table
from sqlalchemy.exc import DBAPIError

from handlechecker.modules.fragment.infrastructure.cache import fragment_checks
from handlechecker.shared.infrastructure import dbsync

_NAMES = Table(
    "names",
    dbsync.metadata,
    Column("username", String(255), primary_key=True, autoincrement=False),
    Column("status", String(255)),
)


def _seed(path: Path, table: Table, rows: list[dict[str, Any]]) -> None:
    """Fixture database through the same facade the code uses (no raw sqlite3)."""
    url = dbsync.url_for(path)
    dbsync.create_table(url, table)
    dbsync.transaction(url, [_insert(table, r) for r in rows])


def _insert(table: Table, row: dict[str, Any]) -> Callable[[str], Any]:
    return lambda _dialect: table.insert().values(**row)


# (label in golden.json, module now). Labels keep the pre-move names so the record stays comparable.
HELP_MODULES = [
    ("handlechecker.names.cli", "handlechecker.runtime.names_cli"),
    ("handlechecker.mtproto.cli", "handlechecker.runtime.mtproto_cli"),
    ("handlechecker.telegram.cli", "handlechecker.runtime.telegram_cli"),
    ("handlechecker.claim", "handlechecker.modules.claim.application.claim"),
]
SUBCOMMAND = re.compile(r"\{([a-z0-9_,\-]+)\}")


def _run_help(module: str, argv: list[str]) -> dict[str, Any]:
    saved = sys.argv
    # argparse takes the program name from argv[0] when the parser is built.
    sys.argv = ["handlechecker", *argv]
    buf = io.StringIO()
    code: int | None = None
    try:
        mod = importlib.import_module(module)
        with contextlib.redirect_stdout(buf):
            mod.main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else None
    finally:
        sys.argv = saved
    # Wrapping depends on the program name, so the interface is recorded instead of the text:
    # exit code, long options and subcommand names.
    text = buf.getvalue()
    flags = sorted(set(re.findall(r"--[a-z][a-z0-9-]*", text)))
    commands = sorted({c for group in SUBCOMMAND.findall(text) for c in group.split(",")})
    return {"exit": code, "flags": flags, "commands": commands}


def help_screens() -> dict[str, Any]:
    out: dict[str, Any] = {}
    for label, module in HELP_MODULES:
        top = _run_help(module, ["--help"])
        out[f"{label} --help"] = top
        for sub in top["commands"]:
            out[f"{label} {sub} --help"] = _run_help(module, [sub, "--help"])
    return out


def _safe(fn: Any, *args: Any) -> Any:
    """Record the result, or the exception type: a changed error is a behaviour change too."""
    try:
        return fn(*args)
    except DBAPIError:
        # A database error is recorded under the sqlite name on every engine (PostgreSQL and MySQL
        # raise ProgrammingError for a missing table, SQLite raises OperationalError).
        return {"error": "OperationalError"}
    except Exception as e:  # characterization records any failure
        return {"error": type(e).__name__}


def _as_plain(value: Any) -> Any:
    if isinstance(value, tuple):
        return [_as_plain(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(_as_plain(v) for v in value)
    if isinstance(value, dict):
        return {str(k): _as_plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_as_plain(v) for v in value]
    if hasattr(value, "most_common"):
        return {str(k): v for k, v in value.most_common()}
    return value


def fragment_helpers(tmp: Path) -> dict[str, Any]:
    from handlechecker.runtime import fragment_cli as frag

    tmp.mkdir(parents=True, exist_ok=True)
    jsonl = tmp / "targets.jsonl"
    lines = ['{"username": "abcde"}', '{"username": "fghij"}', '{"username": "abcde"}']
    jsonl.write_text("\n".join(lines) + "\n", encoding="utf-8")
    db = tmp / "fragment.sqlite"
    _seed(db, fragment_checks, [{"username": "abcde", "status": "unlisted", "checked_at": 0.0}])
    dbsync.reset_engines()  # release the file before the scenario is read
    return {
        "load_target_set": _as_plain(_safe(frag._load_target_set, jsonl)),
        "count_covered": _safe(frag._count_covered, db, {"abcde", "zzzzz"}),
        "status_label": [
            frag._status_label(running=False, covered=0, unique_total=0),
            frag._status_label(running=True, covered=3, unique_total=10),
            frag._status_label(running=False, covered=10, unique_total=10),
        ],
    }


def names_helpers(tmp: Path) -> dict[str, Any]:
    from handlechecker.runtime import names_cli as names

    tmp.mkdir(parents=True, exist_ok=True)
    src = tmp / "candidates.txt"
    src.write_text("abcde\nxyzuv\n", encoding="utf-8")
    db = tmp / "names.sqlite"
    _seed(
        db,
        _NAMES,
        [{"username": "abcde", "status": "free"}, {"username": "xyzuv", "status": "taken"}],
    )
    return {
        "load_candidate_usernames": _safe(names._load_candidate_usernames, src),
        "progress_for_usernames": _as_plain(
            _safe(names._progress_for_usernames, {"abcde", "nope"}, db, "names")
        ),
        "progress_unknown_table": _safe(names._progress_for_usernames, {"abcde"}, db, "missing"),
    }


def capture(tmp: Path) -> dict[str, Any]:
    data: dict[str, Any] = {"help": help_screens()}
    data["fragment_helpers"] = fragment_helpers(tmp / "fragment")
    data["names_helpers"] = names_helpers(tmp / "names")
    return data
