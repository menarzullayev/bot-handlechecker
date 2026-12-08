"""MTProto tekshiruv natijalari uchun SQLite cache."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from handlechecker.modules.mtproto.infrastructure.check import MtprotoResult, MtprotoStatus
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR

DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "cache" / "mtproto_checks.sqlite"


class MtprotoCache:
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
            CREATE TABLE IF NOT EXISTS mtproto_checks (
                username TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                available INTEGER,
                slot INTEGER,
                latency_ms REAL,
                error TEXT,
                error_code TEXT,
                checked_at REAL NOT NULL
            )
            """
        )
        self._conn.commit()

    def known_usernames(self) -> set[str]:
        with self._lock:
            rows = self._conn.execute("SELECT username FROM mtproto_checks").fetchall()
        return {row[0] for row in rows}

    def count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) FROM mtproto_checks").fetchone()
        return int(row[0])

    def status_counts(self) -> list[tuple[str, int]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT status, COUNT(*) FROM mtproto_checks GROUP BY status ORDER BY 2 DESC"
            ).fetchall()
        return [(str(s), int(n)) for s, n in rows]

    def get(self, username: str) -> MtprotoResult | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT username, status, available, slot, latency_ms, error, error_code
                FROM mtproto_checks WHERE username = ?
                """,
                (username,),
            ).fetchone()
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
        with self._lock:
            self._conn.executemany(
                """
                INSERT INTO mtproto_checks (
                    username, status, available, slot, latency_ms, error, error_code, checked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(username) DO UPDATE SET
                    status=excluded.status,
                    available=excluded.available,
                    slot=excluded.slot,
                    latency_ms=excluded.latency_ms,
                    error=excluded.error,
                    error_code=excluded.error_code,
                    checked_at=excluded.checked_at
                """,
                [
                    (
                        r.username,
                        r.status.value,
                        None if r.available is None else int(r.available),
                        r.slot,
                        r.latency_ms,
                        r.error,
                        r.error_code,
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
