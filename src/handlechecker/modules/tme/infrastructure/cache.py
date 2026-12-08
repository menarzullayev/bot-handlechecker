"""t.me tekshiruv natijalari uchun SQLite cache."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from handlechecker.modules.tme.infrastructure.scrape import TmeResult, TmeStatus
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR

DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "cache" / "tme_checks.sqlite"


class TmeCache:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DEFAULT_DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tme_checks (
                username TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                og_title TEXT,
                page_title TEXT,
                page_extra TEXT,
                http_status INTEGER,
                error TEXT,
                checked_at REAL NOT NULL
            )
            """
        )
        self._conn.commit()

    def known_usernames(self) -> set[str]:
        with self._lock:
            rows = self._conn.execute("SELECT username FROM tme_checks").fetchall()
        return {row[0] for row in rows}

    def get(self, username: str) -> TmeResult | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT username, status, og_title, page_title, page_extra, http_status, error
                FROM tme_checks WHERE username = ?
                """,
                (username,),
            ).fetchone()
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

    def put_many(self, results: list[TmeResult]) -> None:
        if not results:
            return
        now = time.time()
        with self._lock:
            self._conn.executemany(
                """
                INSERT INTO tme_checks (
                    username, status, og_title, page_title,
                    page_extra, http_status, error, checked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(username) DO UPDATE SET
                    status=excluded.status,
                    og_title=excluded.og_title,
                    page_title=excluded.page_title,
                    page_extra=excluded.page_extra,
                    http_status=excluded.http_status,
                    error=excluded.error,
                    checked_at=excluded.checked_at
                """,
                [
                    (
                        r.username,
                        r.status.value,
                        r.og_title,
                        r.page_title,
                        r.page_extra,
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

    def close(self) -> None:
        with self._lock:
            self._conn.close()
