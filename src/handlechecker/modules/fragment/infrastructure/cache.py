"""Fragment tekshiruv natijalari uchun SQLite cache."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from handlechecker.modules.fragment.infrastructure.scrape import FragmentResult, FragmentStatus
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR

DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "cache" / "fragment_checks.sqlite"


class FragmentCache:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DEFAULT_DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA cache_size=-64000")
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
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
        )
        self._conn.commit()

    def known_usernames(self) -> set[str]:
        with self._lock:
            rows = self._conn.execute("SELECT username FROM fragment_checks").fetchall()
        return {row[0] for row in rows}

    def get(self, username: str) -> FragmentResult | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT username, status, raw_status, min_bid_ton, http_status, error
                FROM fragment_checks WHERE username = ?
                """,
                (username,),
            ).fetchone()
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

    def put(self, result: FragmentResult) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO fragment_checks (
                    username, status, raw_status, min_bid_ton, http_status, error, checked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(username) DO UPDATE SET
                    status=excluded.status,
                    raw_status=excluded.raw_status,
                    min_bid_ton=excluded.min_bid_ton,
                    http_status=excluded.http_status,
                    error=excluded.error,
                    checked_at=excluded.checked_at
                """,
                (
                    result.username,
                    result.status.value,
                    result.raw_status,
                    result.min_bid_ton,
                    result.http_status,
                    result.error,
                    time.time(),
                ),
            )

    def put_many(self, results: list[FragmentResult]) -> None:
        if not results:
            return
        now = time.time()
        with self._lock:
            self._conn.executemany(
                """
                INSERT INTO fragment_checks (
                    username, status, raw_status, min_bid_ton, http_status, error, checked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(username) DO UPDATE SET
                    status=excluded.status,
                    raw_status=excluded.raw_status,
                    min_bid_ton=excluded.min_bid_ton,
                    http_status=excluded.http_status,
                    error=excluded.error,
                    checked_at=excluded.checked_at
                """,
                [
                    (
                        r.username,
                        r.status.value,
                        r.raw_status,
                        r.min_bid_ton,
                        r.http_status,
                        r.error,
                        now,
                    )
                    for r in results
                ],
            )

    def commit(self) -> None:
        with self._lock:
            self._conn.commit()

    def count_by_status(self) -> dict[str, int]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT status, COUNT(*) FROM fragment_checks GROUP BY status ORDER BY COUNT(*) DESC"
            ).fetchall()
        return {status: count for status, count in rows}

    def total(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM fragment_checks").fetchone()
        return int(row[0]) if row else 0

    def close(self) -> None:
        with self._lock:
            self._conn.close()
