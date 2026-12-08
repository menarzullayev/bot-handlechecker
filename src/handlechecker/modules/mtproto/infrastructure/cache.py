"""MTProto tekshiruv natijalari uchun cache (0008.45: SQLAlchemy, SQLite/PostgreSQL/MySQL)."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from sqlalchemy import Column, Float, Integer, String, Table, Text, func, select

from handlechecker.modules.mtproto.infrastructure.check import MtprotoResult, MtprotoStatus
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure import dbsync

DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "cache" / "mtproto_checks.sqlite"

_KEY = String(255).with_variant(Text(), "sqlite")
mtproto_checks = Table(
    "mtproto_checks",
    dbsync.metadata,
    Column("username", _KEY, primary_key=True, autoincrement=False),
    Column("status", Text, nullable=False),
    Column("available", Integer),
    Column("slot", Integer),
    Column("latency_ms", Float),
    Column("error", Text),
    Column("error_code", Text),
    Column("checked_at", Float, nullable=False),
)


class MtprotoCache:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DEFAULT_DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._url = dbsync.url_for(self.path)
        dbsync.create_table(self._url, mtproto_checks)

    def known_usernames(self) -> set[str]:
        with self._lock:
            rows = dbsync.fetch(self._url, select(mtproto_checks.c.username))
        return {row[0] for row in rows}

    def count(self) -> int:
        with self._lock:
            row = dbsync.fetch_one(self._url, select(func.count()).select_from(mtproto_checks))
        return int(row[0]) if row else 0

    def status_counts(self) -> list[tuple[str, int]]:
        with self._lock:
            rows = dbsync.fetch(
                self._url,
                select(mtproto_checks.c.status, func.count())
                .group_by(mtproto_checks.c.status)
                .order_by(func.count().desc()),
            )
        return [(str(s), int(n)) for s, n in rows]

    def get(self, username: str) -> MtprotoResult | None:
        with self._lock:
            row = dbsync.fetch_one(
                self._url,
                select(
                    mtproto_checks.c.username,
                    mtproto_checks.c.status,
                    mtproto_checks.c.available,
                    mtproto_checks.c.slot,
                    mtproto_checks.c.latency_ms,
                    mtproto_checks.c.error,
                    mtproto_checks.c.error_code,
                ).where(mtproto_checks.c.username == username),
            )
        if row is None:
            return None
        avail = row[2]
        return MtprotoResult(
            username=row[0],
            status=MtprotoStatus(row[1]),
            available=None if avail is None else bool(avail),
            slot=int(row[3] or 0),
            latency_ms=float(row[4] or 0),
            error=row[5],
            error_code=row[6],
        )

    def put_many(self, results: list[MtprotoResult]) -> None:
        if not results:
            return
        now = time.time()
        rows = [
            {
                "username": r.username,
                "status": r.status.value,
                "available": None if r.available is None else int(r.available),
                "slot": r.slot,
                "latency_ms": r.latency_ms,
                "error": r.error,
                "error_code": r.error_code,
                "checked_at": now,
            }
            for r in results
        ]
        with self._lock:
            dbsync.transaction(
                self._url,
                [dbsync.upsert_builder(mtproto_checks, row, ("username",)) for row in rows],
            )

    def commit(self) -> None:
        """Kept for callers; every write commits on its own."""

    def close(self) -> None:
        """Connections are pooled per URL; nothing to close per cache."""
