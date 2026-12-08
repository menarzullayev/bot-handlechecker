"""Per-dialect upserts of the check caches (0008.45): compiled, so each branch runs on every leg."""

from typing import Any

import pytest
from sqlalchemy.dialects import mysql, postgresql, sqlite

from handlechecker.modules.tme.infrastructure.cache import tme_checks
from handlechecker.shared.infrastructure import dbsync

ROW: dict[str, Any] = {
    "username": "abcde",
    "status": "unlisted",
    "og_title": None,
    "page_title": None,
    "page_extra": None,
    "http_status": 200,
    "error": None,
    "checked_at": 1.0,
}


def _compile(dialect: str, stmt: Any) -> str:
    module = {"mysql": mysql, "postgresql": postgresql, "sqlite": sqlite}[dialect]
    return str(stmt.compile(dialect=module.dialect()))


@pytest.mark.parametrize(
    ("dialect", "marker"),
    [
        ("sqlite", "ON CONFLICT (username) DO UPDATE SET status = excluded.status"),
        ("postgresql", "ON CONFLICT (username) DO UPDATE SET status = excluded.status"),
        ("mysql", "ON DUPLICATE KEY UPDATE status = VALUES(status)"),
        ("mariadb", "ON DUPLICATE KEY UPDATE status = VALUES(status)"),
    ],
)
def test_every_dialect_updates_the_checked_columns(dialect: str, marker: str) -> None:
    stmt = dbsync.upsert(dialect, tme_checks, ROW, ("username",))
    assert marker in _compile("mysql" if dialect == "mariadb" else dialect, stmt)


def test_unknown_dialect_is_refused() -> None:
    with pytest.raises(RuntimeError, match="unsupported database dialect"):
        dbsync.upsert("oracle", tme_checks, ROW, ("username",))
