"""t.me filtr CLI."""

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
from handlechecker.modules.tme.application.filter import DEFAULT_SOURCE, STATS_PATH, run_tme_filter
from handlechecker.modules.tme.infrastructure.cache import DEFAULT_DB_PATH
from handlechecker.shared.i18n import t


@cli
def filter_main() -> None:
    parser = argparse.ArgumentParser(description="t.me HTTP filtr (1-qavat)")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="Kirish JSONL")
    parser.add_argument("--workers", type=int, default=32, help="Parallel HTTP workerlar")
    parser.add_argument("--limit", type=int, default=None, help="Faqat N ta (test)")
    parser.add_argument("--no-resume", action="store_true", help="Cache'ni e'tiborsiz qoldirish")
    args = parser.parse_args()

    print(t("tme-start", workers=str(args.workers)))
    stats = asyncio.run(
        run_tme_filter(
            source=args.source,
            workers=args.workers,
            limit=args.limit,
            resume=not args.no_resume,
        )
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(
        "\n"
        + t(
            "tme-next",
            kept=f"{stats['maybe_free_kept']:,}",
            total=f"{stats['source_total']:,}",
            pct=f"{100 * stats['maybe_free_kept'] / max(stats['source_total'], 1):.1f}",
        )
    )
    print(t("tme-removed", count=f"{stats['taken_filtered']:,}"))
    print(t("tme-stats", path=str(STATS_PATH)))


def _running() -> bool:
    if shutil.which("pgrep") is None:
        return False
    out = subprocess.run(
        ["pgrep", "-f", "hc-filter-tme"],  # noqa: S607 - pgrep is a system tool on PATH by design
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(out.stdout.strip())


@cli
def watch_main() -> None:
    start_watch_health()
    parser = argparse.ArgumentParser(description="t.me skaner — live kuzatish")
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--total", type=int, default=39_030)
    args = parser.parse_args()

    prev_count: int | None = None
    prev_time: float | None = None

    try:
        while True:
            if sys.stdout.isatty():
                print("\033[2J\033[H", end="")

            now = time.time()
            conn = sqlite3.connect(args.db)
            checked = conn.execute("SELECT COUNT(*) FROM tme_checks").fetchone()[0]
            rows = conn.execute(
                "SELECT status, COUNT(*) FROM tme_checks GROUP BY status ORDER BY 2 DESC"
            ).fetchall()
            conn.close()

            rate = 0.0
            eta_min = 0.0
            if prev_count is not None and prev_time and checked > prev_count:
                dt = now - prev_time
                if dt > 0:
                    rate = (checked - prev_count) / dt
                    eta_min = max(args.total - checked, 0) / rate / 60 if rate > 0 else 0

            prev_count = checked
            prev_time = now

            maybe = next((n for s, n in rows if s == "maybe_free"), 0)
            taken = next((n for s, n in rows if s == "taken"), 0)
            pct = 100 * checked / args.total if args.total else 0
            bar = "█" * int(40 * checked / args.total) + "░" * (40 - int(40 * checked / args.total))

            print(t("tme-live"))
            print("=" * 50)
            print(t("tme-job", state=t("state-running") if _running() else t("state-stopped")))
            print(
                t("tme-progress", checked=f"{checked:,}", total=f"{args.total:,}", pct=f"{pct:.2f}")
            )
            print("           " + t("tme-bar", bar=bar))
            if rate:
                print(t("tme-rate", rate=f"{rate:.1f}", eta=f"{eta_min:.0f}"))
            print(t("tme-maybe", maybe=f"{maybe:,}", taken=f"{taken:,}"))
            print()
            for status, count in rows:
                print(f"  {status:12} {count:>8,}")
            print("\n" + t("tme-tick", time=time.strftime("%H:%M:%S")))
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\n" + t("tme-stopped"))
