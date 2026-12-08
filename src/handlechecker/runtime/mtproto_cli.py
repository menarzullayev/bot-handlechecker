"""MTProto account.checkUsername CLI."""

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
from handlechecker.modules.mtproto.application.filter import (
    DEFAULT_FLOOD_STOP_SEC,
    DEFAULT_PROBE_LIMIT,
    DEFAULT_SOURCE,
    FILTER_STATS_PATH,
    PROBE_STATS_PATH,
    RATE_PLAN_PATH,
    run_mtproto_filter,
    run_mtproto_probe,
)
from handlechecker.modules.mtproto.infrastructure.cache import DEFAULT_DB_PATH


@cli
def main() -> None:
    parser = argparse.ArgumentParser(description="MTProto account.checkUsername")
    sub = parser.add_subparsers(dest="command", required=True)

    p_probe = sub.add_parser("probe", help="Limit o'lchash (tasodifiy namuna)")
    p_probe.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    p_probe.add_argument("--limit", type=int, default=DEFAULT_PROBE_LIMIT)
    p_probe.add_argument("--flood-stop", type=int, default=DEFAULT_FLOOD_STOP_SEC)
    p_probe.add_argument("--no-resume", action="store_true")

    p_filter = sub.add_parser("filter", help="To'liq MTProto filtr")
    p_filter.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    p_filter.add_argument(
        "--delay", type=float, default=None, help="Har account so'rov orasidagi delay (s)"
    )
    p_filter.add_argument("--daily-limit-per-account", type=int, default=None)
    p_filter.add_argument("--no-resume", action="store_true")

    p_watch = sub.add_parser("watch", help="Live progress")
    p_watch.add_argument("--interval", type=float, default=5.0)
    p_watch.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    p_watch.add_argument("--total", type=int, default=38_474)

    args = parser.parse_args()

    if args.command == "probe":
        print(f"MTProto probe boshlandi (limit={args.limit}, flood-stop={args.flood_stop}s)...")
        stats = asyncio.run(
            run_mtproto_probe(
                source=args.source,
                limit=args.limit,
                resume=not args.no_resume,
                flood_stop_sec=args.flood_stop,
            )
        )
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        print(f"\nProbe stats: {PROBE_STATS_PATH}")
        print(f"Rate plan:   {RATE_PLAN_PATH}")
        if stats.get("rate_plan"):
            rp = stats["rate_plan"]
            print(
                f"Tavsiya: delay={rp.get('delay_sec_per_account')}s/account, "
                f"~{rp.get('estimated_checks_per_day')}/kun, "
                f"ETA ~{rp.get('estimated_full_scan_days')} kun"
            )
        return

    if args.command == "filter":
        print("MTProto filter boshlandi...")
        stats = asyncio.run(
            run_mtproto_filter(
                source=args.source,
                resume=not args.no_resume,
                delay_sec=args.delay,
                daily_limit_per_account=args.daily_limit_per_account,
            )
        )
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        print(f"\nTasdiqlangan bo'sh: {stats.get('available', 0):,}")
        print(f"Band:               {stats.get('taken', 0):,}")
        print(f"Stats: {FILTER_STATS_PATH}")
        return

    if args.command == "watch":
        _watch(args.interval, args.db, args.total)


def _running() -> bool:
    if shutil.which("pgrep") is None:
        return False
    out = subprocess.run(["pgrep", "-f", "hc-mtproto"], capture_output=True, text=True, check=False)  # noqa: S607 - pgrep is a system tool on PATH by design
    return bool(out.stdout.strip())


def _watch(interval: float, db: Path, total: int) -> None:
    prev_count: int | None = None
    prev_time: float | None = None

    try:
        while True:
            if sys.stdout.isatty():
                print("\033[2J\033[H", end="")

            now = time.time()
            conn = sqlite3.connect(db)
            checked = conn.execute("SELECT COUNT(*) FROM mtproto_checks").fetchone()[0]
            rows = conn.execute(
                "SELECT status, COUNT(*) FROM mtproto_checks GROUP BY status ORDER BY 2 DESC"
            ).fetchall()
            conn.close()

            rate = 0.0
            eta_min = 0.0
            if prev_count is not None and prev_time and checked > prev_count:
                dt = now - prev_time
                if dt > 0:
                    rate = (checked - prev_count) / dt
                    eta_min = max(total - checked, 0) / rate / 60 if rate > 0 else 0

            prev_count = checked
            prev_time = now

            avail = next((n for s, n in rows if s == "available"), 0)
            taken = next((n for s, n in rows if s == "taken"), 0)
            pct = 100 * checked / total if total else 0
            filled = int(40 * checked / total) if total else 0
            bar = "█" * filled + "░" * (40 - filled)

            print("MTProto skaner — live")
            print("=" * 50)
            print(f"Jarayon:   {'✅ ishlayapti' if _running() else '⏹ to‘xtagan'}")
            print(f"Progress:  {checked:,} / {total:,}  ({pct:.2f}%)")
            print(f"           [{bar}]")
            if rate:
                print(f"Tezlik:    {rate:.1f}/s  |  ETA: ~{eta_min:.0f} min")
            print(f"available: {avail:,}  |  taken: {taken:,}")
            print()
            for status, count in rows:
                print(f"  {status:12} {count:>8,}")
            print(f"\n{time.strftime('%H:%M:%S')}  (Ctrl+C)")
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nTo‘xtatildi.")
