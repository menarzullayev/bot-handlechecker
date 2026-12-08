"""Fragment tekshiruv natijalari uchun cache (0008.45: SQLAlchemy, SQLite/PostgreSQL/MySQL)."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from sqlalchemy import Column, Float, Integer, String, Table, Text, func, select

from handlechecker.modules.fragment.infrastructure.scrape import FragmentResult, FragmentStatus
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure import dbsync

DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "cache" / "fragment_checks.sqlite"

_KEY = String(255).with_variant(Text(), "sqlite")  # MySQL needs a length on a key
fragment_checks = Table(
    "fragment_checks",
    dbsync.metadata,
    Column("username", _KEY, primary_key=True, autoincrement=False),
    Column("status", Text, nullable=False),
    Column("raw_status", Text),
    Column("min_bid_ton", Text),
    Column("http_status", Integer),
    Column("error", Text),
    Column("checked_at", Float, nullable=False),
)


class FragmentCache:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DEFAULT_DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._url = dbsync.url_for(self.path)
        dbsync.create_table(self._url, fragment_checks)

    def known_usernames(self) -> set[str]:
        with self._lock:
            rows = dbsync.fetch(self._url, select(fragment_checks.c.username))
        return {row[0] for row in rows}

    def get(self, username: str) -> FragmentResult | None:
        with self._lock:
            row = dbsync.fetch_one(
                self._url,
                select(
                    fragment_checks.c.username,
                    fragment_checks.c.status,
                    fragment_checks.c.raw_status,
                    fragment_checks.c.min_bid_ton,
                    fragment_checks.c.http_status,
                    fragment_checks.c.error,
                ).where(fragment_checks.c.username == username),
            )
        if row is None:
            return None
        return FragmentResult(
            username=row[0],
            status=FragmentStatus(row[1]),
            raw_status=row[2],
            min_bid_ton=row[3],
            http_status=row[4],
            error=row[5],
        )

    def _row(self, r: FragmentResult, now: float) -> dict[str, object]:
        return {
            "username": r.username,
            "status": r.status.value,
            "raw_status": r.raw_status,
            "min_bid_ton": r.min_bid_ton,
            "http_status": r.http_status,
            "error": r.error,
            "checked_at": now,
        }

    def put(self, result: FragmentResult) -> None:
        self.put_many([result])

    def put_many(self, results: list[FragmentResult]) -> None:
        if not results:
            return
        now = time.time()
        rows = [self._row(r, now) for r in results]
        with self._lock:
            dbsync.transaction(
                self._url,
                [dbsync.upsert_builder(fragment_checks, row, ("username",)) for row in rows],
            )

    def commit(self) -> None:
        """Kept for callers; every write commits on its own."""

    def count_by_status(self) -> dict[str, int]:
        with self._lock:
            rows = dbsync.fetch(
                self._url,
                select(fragment_checks.c.status, func.count())
                .group_by(fragment_checks.c.status)
                .order_by(func.count().desc()),
            )
        return {str(s): int(n) for s, n in rows}

    def total(self) -> int:
        with self._lock:
            row = dbsync.fetch_one(self._url, select(func.count()).select_from(fragment_checks))
        return int(row[0]) if row else 0

    def close(self) -> None:
        """Connections are pooled per URL; nothing to close per cache."""
