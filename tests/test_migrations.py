"""Alembic (0008.45): a cache file made by the old sqlite3 code keeps its rows, and the migration
round trip works on whatever DATABASE_URL names (db-matrix: SQLite, PostgreSQL, MySQL)."""

import os
import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from handlechecker.modules.fragment.infrastructure.cache import FragmentCache
from handlechecker.shared.infrastructure import dbsync

ROOT = Path(__file__).resolve().parents[1]

# The fragment cache table as the sqlite3 code created it (before 0008.45), verbatim.
LEGACY_DDL = """
CREATE TABLE IF NOT EXISTS fragment_checks (
    username TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    raw_status TEXT,
    min_bid_ton TEXT,
    http_status INTEGER,
    error TEXT,
    checked_at REAL NOT NULL
)
"""


@pytest.fixture
def alembic_cfg() -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    return cfg


def test_existing_sqlite3_cache_keeps_its_rows(
    tmp_path: Path, alembic_cfg: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = tmp_path / "fragment_checks.sqlite"
    con = sqlite3.connect(old)
    con.execute(LEGACY_DDL)
    con.execute(
        "INSERT INTO fragment_checks VALUES ('abcde', 'unlisted', 'x', NULL, 200, NULL, 1.5)"
    )
    con.commit()
    con.close()
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{old}")

    command.upgrade(alembic_cfg, "head")

    con = sqlite3.connect(old)
    assert con.execute("SELECT status, checked_at FROM fragment_checks").fetchall() == [
        ("unlisted", 1.5)
    ]
    assert con.execute("SELECT version_num FROM alembic_version").fetchone() == ("0001",)
    con.close()
    # The bot's own startup on the adopted file keeps reading the old row.
    assert FragmentCache(old).known_usernames() == {"abcde"}
    dbsync.reset_engines()


def test_migration_round_trip_on_configured_engine(
    alembic_cfg: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        os.environ.get("DATABASE_URL") or f"sqlite+aiosqlite:///{tmp_path / 'round.sqlite'}",
    )
    command.upgrade(alembic_cfg, "head")
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")
    cache = FragmentCache(tmp_path / "round.sqlite")
    assert cache.total() == 0
    dbsync.reset_engines()


def test_one_process_migrates_two_databases(
    alembic_cfg: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """env.py reads the URL on every run: the second database gets its own tables."""
    first = tmp_path / "first.sqlite"
    second = tmp_path / "second.sqlite"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{first}")
    command.upgrade(alembic_cfg, "head")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{second}")
    command.upgrade(alembic_cfg, "head")
    dbsync.reset_engines()
    for path in (first, second):
        con = sqlite3.connect(path)
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        con.close()
        assert {"fragment_checks", "mtproto_checks", "tme_checks"} <= tables, path
