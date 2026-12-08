"""t.me tekshiruv natijalari uchun cache (0008.45: SQLAlchemy, SQLite/PostgreSQL/MySQL)."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from sqlalchemy import Column, Float, Integer, String, Table, Text, func, select

from handlechecker.modules.tme.infrastructure.scrape import TmeResult, TmeStatus
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure import dbsync

DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "cache" / "tme_checks.sqlite"

_KEY = String(255).with_variant(Text(), "sqlite")
tme_checks = Table(
    "tme_checks",
    dbsync.metadata,
    Column("username", _KEY, primary_key=True, autoincrement=False),
    Column("status", Text, nullable=False),
    Column("og_title", Text),
    Column("page_title", Text),
    Column("page_extra", Text),
    Column("http_status", Integer),
    Column("error", Text),
    Column("checked_at", Float, nullable=False),
)


class TmeCache:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DEFAULT_DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._url = dbsync.url_for(self.path)
        dbsync.create_table(self._url, tme_checks)

    def known_usernames(self) -> set[str]:
        with self._lock:
            rows = dbsync.fetch(self._url, select(tme_checks.c.username))
        return {row[0] for row in rows}

    def get(self, username: str) -> TmeResult | None:
        with self._lock:
            row = dbsync.fetch_one(
                self._url,
                select(
                    tme_checks.c.username,
                    tme_checks.c.status,
                    tme_checks.c.og_title,
                    tme_checks.c.page_title,
                    tme_checks.c.page_extra,
                    tme_checks.c.http_status,
                    tme_checks.c.error,
                ).where(tme_checks.c.username == username),
            )
        if row is None:
            return None
        return TmeResult(
            username=row[0],
            status=TmeStatus(row[1]),
            og_title=row[2],
            page_title=row[3],
            page_extra=row[4],
            http_status=row[5],
            error=row[6],
        )

    def count_checked(self) -> int:
        with self._lock:
            row = dbsync.fetch_one(self._url, select(func.count()).select_from(tme_checks))
        return int(row[0]) if row else 0

    def status_counts(self) -> list[tuple[str, int]]:
        with self._lock:
            rows = dbsync.fetch(
                self._url,
                select(tme_checks.c.status, func.count())
                .group_by(tme_checks.c.status)
                .order_by(func.count().desc()),
            )
        return [(str(s), int(n)) for s, n in rows]

    def put_many(self, results: list[TmeResult]) -> None:
        if not results:
            return
        now = time.time()
        rows = [
            {
                "username": r.username,
                "status": r.status.value,
                "og_title": r.og_title,
                "page_title": r.page_title,
                "page_extra": r.page_extra,
                "http_status": r.http_status,
                "error": r.error,
                "checked_at": now,
            }
            for r in results
        ]
        with self._lock:
            dbsync.transaction(
                self._url,
                [dbsync.upsert_builder(tme_checks, row, ("username",)) for row in rows],
            )

    def commit(self) -> None:
        """Kept for callers; every write commits on its own."""

    def close(self) -> None:
        """Connections are pooled per URL; nothing to close per cache."""
