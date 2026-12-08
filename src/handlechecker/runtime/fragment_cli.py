"""Fragment filtr CLI."""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from handlechecker.infrastructure.observability.cli import cli
from handlechecker.infrastructure.observability.health import start_watch_health
from handlechecker.modules.fragment.application.filter import run_fragment_filter
from handlechecker.modules.fragment.infrastructure.cache import DEFAULT_DB_PATH
from handlechecker.modules.words.application.pipeline import CANDIDATES_PATH

TOTAL_CANDIDATES = 488_973


def _load_target_set(source: Path) -> tuple[int, int, set[str]]:
    """JSONL qatorlari, noyob username soni, noyob to'plam."""
    usernames: set[str] = set()
    lines = 0
    with source.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            lines += 1
            usernames.add(json.loads(line)["username"])
    return lines, len(usernames), usernames


def _count_covered(db_path: Path, targets: set[str]) -> int:
    conn = sqlite3.connect(db_path)
    try:
        known = {row[0] for row in conn.execute("SELECT username FROM fragment_checks")}
    finally:
        conn.close()
    return len(known & targets)


def _status_label(*, running: bool, covered: int, unique_total: int) -> str:
    if running:
        return "✅ ishlayapti"
    if unique_total and covered >= unique_total:
        return "✅ tugadi"
    remaining = max(unique_total - covered, 0)
    return f"⏹ to‘xtagan (qoldi {remaining:,} unique)"


def _scan_running() -> bool:
    if shutil.which("pgrep") is None:
        return False
    try:
        out = subprocess.run(
            ["pgrep", "-f", "hc-filter-fragment"],  # noqa: S607 - pgrep is a system tool on PATH by design
            capture_output=True,
            text=True,
            check=False,
        )
        return bool(out.stdout.strip())
    except OSError:
        return False


def _read_progress(db_path: Path) -> tuple[int, list[tuple[str, int]]]:
    conn = sqlite3.connect(db_path)
    try:
        total = conn.execute("SELECT COUNT(*) FROM fragment_checks").fetchone()[0]
        rows = conn.execute(
            "SELECT status, COUNT(*) FROM fragment_checks GROUP BY status ORDER BY 2 DESC"
        ).fetchall()
        return int(total), [(str(s), int(n)) for s, n in rows]
    finally:
        conn.close()


@cli
def watch_main() -> None:
    start_watch_health()
    parser = argparse.ArgumentParser(description="Fragment skaner — live kuzatish")
    parser.add_argument("--interval", type=float, default=5.0, help="Yangilash intervali (sek)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite cache yo'li")
    parser.add_argument("--source", type=Path, default=CANDIDATES_PATH, help="Nomzodlar JSONL")
    parser.add_argument(
        "--total",
        type=int,
        default=None,
        help="Jami qatorlar (default: source JSONL)",
    )
    args = parser.parse_args()

    line_total, unique_total, targets = _load_target_set(args.source)
    if args.total is None:
        args.total = line_total

    prev_count: int | None = None
    prev_time: float | None = None

    try:
        while True:
            if sys.stdout.isatty():
                print("\033[2J\033[H", end="")

            now = time.time()
            running = _scan_running()
            db_total, rows = _read_progress(args.db)
            covered = _count_covered(args.db, targets)

            rate = 0.0
            eta_h = 0.0
            if prev_count is not None and prev_time is not None and covered > prev_count:
                dt = now - prev_time
                if dt > 0:
                    rate = (covered - prev_count) / dt
                    remaining = max(unique_total - covered, 0)
                    eta_h = (remaining / rate / 3600) if rate > 0 else 0.0

            prev_count = covered
            prev_time = now

            unlisted = next((n for s, n in rows if s == "unlisted"), 0)
            filtered = sum(n for s, n in rows if s not in ("unlisted", "error"))
            errors = next((n for s, n in rows if s == "error"), 0)
            pct = 100 * covered / unique_total if unique_total else 0
            dupes = max(args.total - unique_total, 0)

            bar_len = 40
            filled = int(bar_len * covered / unique_total) if unique_total else 0
            bar = "█" * filled + "░" * (bar_len - filled)

            print("Fragment skaner — live")
            print(f"{'=' * 50}")
            print(
                f"Jarayon:   {_status_label(running=running, covered=covered, unique_total=unique_total)}"  # noqa: E501 - console status line
            )
            print(f"Progress:  {covered:,} / {unique_total:,} unique  ({pct:.2f}%)")
            if dupes:
                print(f"           JSONL qatorlar: {args.total:,}  (dublikat: {dupes:,})")
            print(f"           [{bar}]")
            print(f"Cache DB:   {db_total:,} yozuv (boshqa manbalar ham bo'lishi mumkin)")
            print(f"Tezlik:    {rate:.1f} username/sek" if rate else "Tezlik:    hisoblanmoqda...")
            if rate > 0 and covered < unique_total:
                print(f"ETA:       ~{eta_h:.1f} soat")
            print(f"Unlisted:  {unlisted:,}  |  Filtered: {filtered:,}  |  Errors: {errors:,}")
            print()
            print("Status:")
            for status, count in rows:
                print(f"  {status:12} {count:>8,}")
            print()
            print(f"Yangilanish: {time.strftime('%H:%M:%S')}  (Ctrl+C chiqish)")

            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nTo‘xtatildi.")


@cli
def filter_main() -> None:
    parser = argparse.ArgumentParser(description="Fragment scrape filtr")
    parser.add_argument("--workers", type=int, default=12, help="Parallel HTTP workerlar")
    parser.add_argument("--limit", type=int, default=None, help="Faqat N ta nomzod (test)")
    parser.add_argument("--no-resume", action="store_true", help="Cache'ni e'tiborsiz qoldirish")
    args = parser.parse_args()

    print(f"Fragment filtr boshlandi (workers={args.workers})...")
    stats = asyncio.run(
        run_fragment_filter(
            workers=args.workers,
            limit=args.limit,
            resume=not args.no_resume,
        )
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(
        f"\nQoldi (unlisted): {stats['unlisted_kept']:,} / {stats['source_total']:,} "
        f"({100 * stats['unlisted_kept'] / max(stats['source_total'], 1):.1f}%)"
    )
    print(f"Chiqarildi: {stats['filtered_out']:,}")
