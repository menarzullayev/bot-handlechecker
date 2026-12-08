"""ismlarim.uz ismlar CLI."""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from sqlalchemy import select, text

from handlechecker.infrastructure.observability.cli import cli
from handlechecker.infrastructure.observability.health import start_watch_health
from handlechecker.modules.fragment.application.filter import run_fragment_filter
from handlechecker.modules.fragment.infrastructure.cache import DEFAULT_DB_PATH as FRAGMENT_DB
from handlechecker.modules.fragment.infrastructure.cache import fragment_checks
from handlechecker.modules.mtproto.application.filter import run_mtproto_filter
from handlechecker.modules.mtproto.infrastructure.cache import mtproto_checks
from handlechecker.modules.names.application.pipeline import (
    CANDIDATES_PATH,
    ISMLARCOM_CANDIDATES_PATH,
    ISMLARCOM_NAMES_RAW_PATH,
    ISMLARCOM_STATS_PATH,
    NAMES_RAW_PATH,
    build_username_candidates,
    save_names,
)
from handlechecker.modules.names.domain.gram_candidates import (
    GRAM_CANDIDATES_PATH,
    build_gram_candidates,
    build_gram_priority_candidates,
)
from handlechecker.modules.names.infrastructure.chinese_candidates import (
    CHINESE_CANDIDATES_PATH,
    CHINESE_TOP100K_PATH,
    build_chinese_candidates,
)
from handlechecker.modules.names.infrastructure.scrape import scrape_ismlarim
from handlechecker.modules.names.infrastructure.scrape_ismlarcom import scrape_ismlarcom
from handlechecker.modules.tme.application.filter import run_tme_filter
from handlechecker.modules.tme.infrastructure.cache import DEFAULT_DB_PATH as TME_DB
from handlechecker.modules.tme.infrastructure.cache import tme_checks
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure import dbsync

UNLISTED_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_fragment_unlisted.jsonl"
FILTERED_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_fragment_filtered.jsonl"
TME_MAYBE_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_tme_maybe_free.jsonl"
TME_TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_tme_taken.jsonl"
CHECK_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_check.stats.json"
MTPROTO_FREE_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_mtproto_free.jsonl"
MTPROTO_TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_mtproto_taken.jsonl"
MTPROTO_ERRORS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_mtproto_errors.jsonl"
MTPROTO_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_mtproto.stats.json"

IC_UNLISTED_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_fragment_unlisted.jsonl"
IC_FILTERED_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_fragment_filtered.jsonl"
IC_TME_MAYBE_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_tme_maybe_free.jsonl"
IC_TME_TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_tme_taken.jsonl"
IC_CHECK_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_check.stats.json"
IC_MTPROTO_FREE_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_mtproto_free.jsonl"
IC_MTPROTO_TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_mtproto_taken.jsonl"
IC_MTPROTO_ERRORS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_mtproto_errors.jsonl"
IC_MTPROTO_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_mtproto.stats.json"
GRAM_UNLISTED_PATH = DEFAULT_DATA_DIR / "processed" / "gram_fragment_unlisted.jsonl"
GRAM_FILTERED_PATH = DEFAULT_DATA_DIR / "processed" / "gram_fragment_filtered.jsonl"
GRAM_TME_MAYBE_PATH = DEFAULT_DATA_DIR / "processed" / "gram_tme_maybe_free.jsonl"
GRAM_TME_TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "gram_tme_taken.jsonl"
GRAM_CHECK_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "gram_check.stats.json"
GRAM_MTPROTO_FREE_PATH = DEFAULT_DATA_DIR / "processed" / "gram_mtproto_free.jsonl"
GRAM_MTPROTO_TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "gram_mtproto_taken.jsonl"
GRAM_MTPROTO_ERRORS_PATH = DEFAULT_DATA_DIR / "processed" / "gram_mtproto_errors.jsonl"
GRAM_MTPROTO_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "gram_mtproto.stats.json"
CN_UNLISTED_PATH = DEFAULT_DATA_DIR / "processed" / "chinese_fragment_unlisted.jsonl"
CN_FILTERED_PATH = DEFAULT_DATA_DIR / "processed" / "chinese_fragment_filtered.jsonl"
CN_FRAGMENT_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "chinese_fragment.stats.json"
FRAGMENT_CACHE = FRAGMENT_DB
TME_CACHE = TME_DB


def _load_candidate_usernames(source: Path | None = None) -> list[str]:
    path = source or CANDIDATES_PATH
    names: list[str] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                names.append(json.loads(line)["username"])
    return names


def _check_running() -> bool:
    if shutil.which("pgrep") is None:
        return False
    out = subprocess.run(
        ["pgrep", "-f", "hc-names check"],  # noqa: S607 - pgrep is a system tool on PATH by design
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(out.stdout.strip())


_CHECK_TABLES = {
    "fragment_checks": fragment_checks,
    "mtproto_checks": mtproto_checks,
    "tme_checks": tme_checks,
}


def _status_rows(db_path: Path, table: str) -> list[tuple[str, str]]:
    tbl = _CHECK_TABLES.get(table)
    if tbl is not None:
        stmt: Any = select(tbl.c.username, tbl.c.status)
    else:  # any other table name (a code constant at every call site)
        stmt = text(f"SELECT username, status FROM {table}")  # noqa: S608  # code constant, not input
    rows = dbsync.fetch(dbsync.url_for(db_path), stmt)
    return [(str(u), str(s)) for u, s in rows]


def _progress_for_usernames(
    usernames: set[str], db_path: Path, table: str
) -> tuple[int, Counter[str]]:
    rows = _status_rows(db_path, table)
    hit = [(u, s) for u, s in rows if u in usernames]
    return len(hit), Counter(s for _, s in hit)


@cli
def watch_main(args: argparse.Namespace) -> None:
    start_watch_health()
    usernames = _load_candidate_usernames(Path(args.source) if args.source else None)
    total = len(usernames)
    username_set = set(usernames)
    prev_frag: int | None = None
    prev_time: float | None = None

    try:
        while True:
            if sys.stdout.isatty():
                print("\033[2J\033[H", end="")

            now = time.time()
            frag_done, frag_status = _progress_for_usernames(
                username_set, FRAGMENT_CACHE, "fragment_checks"
            )
            unlisted = frag_status.get("unlisted", 0)
            unlisted_names = {
                u
                for u, s in _status_rows(FRAGMENT_CACHE, "fragment_checks")
                if u in username_set and s == "unlisted"
            }
            tme_done, tme_status = _progress_for_usernames(unlisted_names, TME_CACHE, "tme_checks")

            rate = 0.0
            eta_min = 0.0
            if prev_frag is not None and prev_time and frag_done > prev_frag:
                dt = now - prev_time
                if dt > 0:
                    rate = (frag_done - prev_frag) / dt
                    eta_min = max(total - frag_done, 0) / rate / 60 if rate > 0 else 0
            prev_frag = frag_done
            prev_time = now

            pct = 100 * frag_done / total if total else 0
            bar = "█" * int(40 * frag_done / total) + "░" * (40 - int(40 * frag_done / total))

            src = str(args.source)
            if "gram" in src:
                label = "GRAM"
            elif "chinese" in src:
                label = "Chinese pinyin"
            elif "ismlarcom" in src:
                label = "ismlar.com"
            else:
                label = "ismlarim.uz"
            print(f"{label} check — live")
            print("=" * 50)
            print(f"Jarayon:   {'✅ ishlayapti' if _check_running() else '⏹ to‘xtagan'}")
            print(f"Fragment:  {frag_done:,} / {total:,}  ({pct:.1f}%)")
            print(f"           [{bar}]")
            if rate:
                print(f"Tezlik:    {rate:.1f}/s  |  ETA: ~{eta_min:.0f} min")
            print(
                f"  unlisted: {unlisted:,}  taken: {frag_status.get('taken', 0):,}  fragment: {frag_status.get('available', 0) + frag_status.get('sold', 0) + frag_status.get('on_auction', 0) + frag_status.get('for_sale', 0):,}"  # noqa: E501 - console status line
            )
            print()
            print(f"t.me:      {tme_done:,} / {len(unlisted_names):,} unlisted")
            print(
                f"  maybe_free: {tme_status.get('maybe_free', 0):,}  taken: {tme_status.get('taken', 0):,}"  # noqa: E501 - console status line
            )
            print(f"\n{time.strftime('%H:%M:%S')}  (Ctrl+C)")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nTo‘xtatildi.")


@cli
def check_main(
    *,
    limit: int | None = 100,
    workers: int = 12,
    source: str | None = None,
    resume: bool = True,
    batch_size: int = 300,
    unlisted_dest: Path | None = None,
    filtered_dest: Path | None = None,
    maybe_free_dest: Path | None = None,
    taken_dest: Path | None = None,
    stats_dest: Path | None = None,
    label: str = "check",
) -> dict[str, Any]:
    source_path = Path(source or CANDIDATES_PATH)
    unlisted_path = unlisted_dest or UNLISTED_PATH
    filtered_path = filtered_dest or FILTERED_PATH
    maybe_path = maybe_free_dest or TME_MAYBE_PATH
    taken_path = taken_dest or TME_TAKEN_PATH
    stats_path = stats_dest or CHECK_STATS_PATH

    if not source_path.is_file():
        print(
            f"Nomzodlar topilmadi: {source_path}. Avval scrape + build ishga tushiring.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    print(f"{label}: Fragment ({source_path.name}, limit={limit or 'all'})...")
    frag_stats = asyncio.run(
        run_fragment_filter(
            source=source_path,
            unlisted_dest=unlisted_path,
            filtered_dest=filtered_path,
            workers=workers,
            limit=limit,
            resume=resume,
            batch_size=batch_size,
        )
    )
    print(f"{label}: t.me ({unlisted_path.name})...")
    tme_stats = asyncio.run(
        run_tme_filter(
            source=unlisted_path,
            maybe_free_dest=maybe_path,
            taken_dest=taken_path,
            workers=workers,
            resume=resume,
        )
    )

    summary = {
        "limit": limit,
        "resume": resume,
        "fragment": frag_stats,
        "tme": tme_stats,
        "paths": {
            "candidates": str(source_path),
            "fragment_unlisted": str(unlisted_path),
            "tme_maybe_free": str(maybe_path),
            "tme_taken": str(taken_path),
        },
    }
    stats_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def mtproto_run(
    *,
    source: Path,
    resume: bool = True,
    delay_sec: float | None = None,
    free_dest: Path,
    taken_dest: Path,
    errors_dest: Path,
    stats_dest: Path,
) -> dict[str, Any]:
    print(f"MTProto filter ({source})...")
    stats = asyncio.run(
        run_mtproto_filter(
            source=source,
            resume=resume,
            delay_sec=delay_sec,
            free_dest=free_dest,
            taken_dest=taken_dest,
            errors_dest=errors_dest,
            stats_dest=stats_dest,
        )
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"\nTasdiqlangan bo'sh: {stats.get('available', 0):,}")
    print(f"Band:               {stats.get('taken', 0):,}")
    print(f"Xatolar:            {stats.get('errors', 0):,}")
    return stats


@cli
def mtproto_main(args: argparse.Namespace) -> None:
    mtproto_run(
        source=Path(args.source),
        resume=args.resume,
        delay_sec=args.delay,
        free_dest=MTPROTO_FREE_PATH,
        taken_dest=MTPROTO_TAKEN_PATH,
        errors_dest=MTPROTO_ERRORS_PATH,
        stats_dest=MTPROTO_STATS_PATH,
    )


@cli
def check_ismlarcom_main(args: argparse.Namespace) -> None:
    check_main(
        limit=args.limit,
        workers=args.workers,
        source=args.source,
        resume=args.resume,
        batch_size=args.batch_size,
        unlisted_dest=IC_UNLISTED_PATH,
        filtered_dest=IC_FILTERED_PATH,
        maybe_free_dest=IC_TME_MAYBE_PATH,
        taken_dest=IC_TME_TAKEN_PATH,
        stats_dest=IC_CHECK_STATS_PATH,
        label="ismlar.com",
    )


@cli
def mtproto_ismlarcom_main(args: argparse.Namespace) -> None:
    mtproto_run(
        source=Path(args.source),
        resume=args.resume,
        delay_sec=args.delay,
        free_dest=IC_MTPROTO_FREE_PATH,
        taken_dest=IC_MTPROTO_TAKEN_PATH,
        errors_dest=IC_MTPROTO_ERRORS_PATH,
        stats_dest=IC_MTPROTO_STATS_PATH,
    )


@cli
def full_ismlarcom_main(args: argparse.Namespace) -> None:
    check_main(
        limit=args.limit,
        workers=args.workers,
        source=args.source,
        resume=args.resume,
        batch_size=args.batch_size,
        unlisted_dest=IC_UNLISTED_PATH,
        filtered_dest=IC_FILTERED_PATH,
        maybe_free_dest=IC_TME_MAYBE_PATH,
        taken_dest=IC_TME_TAKEN_PATH,
        stats_dest=IC_CHECK_STATS_PATH,
        label="ismlar.com",
    )
    mtproto_run(
        source=IC_TME_MAYBE_PATH,
        resume=args.resume,
        delay_sec=args.delay,
        free_dest=IC_MTPROTO_FREE_PATH,
        taken_dest=IC_MTPROTO_TAKEN_PATH,
        errors_dest=IC_MTPROTO_ERRORS_PATH,
        stats_dest=IC_MTPROTO_STATS_PATH,
    )


@cli
def build_chinese_main(args: argparse.Namespace) -> None:
    stats = build_chinese_candidates(
        source=Path(args.source) if args.source else None,
        dest=Path(args.out) if args.out else None,
        limit=args.limit,
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"\nTayyor: {stats['dest']} ({stats['username_candidates']:,} ta username)")


@cli
def check_chinese_main(args: argparse.Namespace) -> None:
    source_path = Path(args.source)
    if not source_path.is_file():
        print(
            f"Nomzodlar topilmadi: {source_path}. Avval build-chinese ishga tushiring.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    print(f"Chinese: Fragment ({source_path.name}, limit={args.limit or 'all'})...")
    frag_stats = asyncio.run(
        run_fragment_filter(
            source=source_path,
            unlisted_dest=CN_UNLISTED_PATH,
            filtered_dest=CN_FILTERED_PATH,
            workers=args.workers,
            limit=args.limit,
            resume=args.resume,
            batch_size=args.batch_size,
        )
    )
    summary = {
        "limit": args.limit,
        "resume": args.resume,
        "fragment": frag_stats,
        "paths": {
            "candidates": str(source_path),
            "fragment_unlisted": str(CN_UNLISTED_PATH),
            "fragment_filtered": str(CN_FILTERED_PATH),
        },
    }
    CN_FRAGMENT_STATS_PATH.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


@cli
def build_gram_main(args: argparse.Namespace) -> None:
    stats = build_gram_candidates()
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"\nTayyor: {stats['dest']} ({stats['username_candidates']} ta username)")


@cli
def build_gram_priority_main(args: argparse.Namespace) -> None:
    stats = build_gram_priority_candidates()
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"\nUstuvor ro'yxat: {stats['dest']} ({stats['username_candidates']} ta)")


@cli
def check_gram_main(args: argparse.Namespace) -> None:
    check_main(
        limit=args.limit,
        workers=args.workers,
        source=args.source,
        resume=args.resume,
        batch_size=args.batch_size,
        unlisted_dest=GRAM_UNLISTED_PATH,
        filtered_dest=GRAM_FILTERED_PATH,
        maybe_free_dest=GRAM_TME_MAYBE_PATH,
        taken_dest=GRAM_TME_TAKEN_PATH,
        stats_dest=GRAM_CHECK_STATS_PATH,
        label="GRAM",
    )


@cli
def mtproto_gram_main(args: argparse.Namespace) -> None:
    mtproto_run(
        source=Path(args.source),
        resume=args.resume,
        delay_sec=args.delay,
        free_dest=GRAM_MTPROTO_FREE_PATH,
        taken_dest=GRAM_MTPROTO_TAKEN_PATH,
        errors_dest=GRAM_MTPROTO_ERRORS_PATH,
        stats_dest=GRAM_MTPROTO_STATS_PATH,
    )


@cli
def full_gram_main(args: argparse.Namespace) -> None:
    check_main(
        limit=args.limit,
        workers=args.workers,
        source=args.source,
        resume=args.resume,
        batch_size=args.batch_size,
        unlisted_dest=GRAM_UNLISTED_PATH,
        filtered_dest=GRAM_FILTERED_PATH,
        maybe_free_dest=GRAM_TME_MAYBE_PATH,
        taken_dest=GRAM_TME_TAKEN_PATH,
        stats_dest=GRAM_CHECK_STATS_PATH,
        label="GRAM",
    )
    mtproto_run(
        source=GRAM_TME_MAYBE_PATH,
        resume=args.resume,
        delay_sec=args.delay,
        free_dest=GRAM_MTPROTO_FREE_PATH,
        taken_dest=GRAM_MTPROTO_TAKEN_PATH,
        errors_dest=GRAM_MTPROTO_ERRORS_PATH,
        stats_dest=GRAM_MTPROTO_STATS_PATH,
    )


@cli
def scrape_ismlarcom_main(args: argparse.Namespace) -> None:
    names = asyncio.run(
        scrape_ismlarcom(
            limit=args.limit,
            fetch_details=not args.no_details,
            use_letters=not args.no_letters,
            workers=args.workers,
            delay_sec=args.delay,
        )
    )
    path = save_names(names, dest=Path(args.out))
    male = sum(1 for n in names if n.gender.value == "male")
    female = sum(1 for n in names if n.gender.value == "female")
    top100 = sum(1 for n in names if n.top100_rank)
    print(f"Yozildi: {path} ({len(names)} ism, o'g'il={male}, qiz={female}, top100={top100})")


@cli
def build_ismlarcom_main(args: argparse.Namespace) -> None:
    stats = build_username_candidates(
        source_path=Path(args.source),
        dest=Path(args.out),
        stats_path=ISMLARCOM_STATS_PATH,
        source_label="ismlar.com",
        limit=args.limit,
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


@cli
def scrape_main(args: argparse.Namespace) -> None:
    names = asyncio.run(
        scrape_ismlarim(
            limit=args.limit,
            fetch_details=not args.no_details,
            workers=args.workers,
            delay_sec=args.delay,
        )
    )
    path = save_names(names, dest=Path(args.out))
    male = sum(1 for n in names if n.gender.value == "male")
    female = sum(1 for n in names if n.gender.value == "female")
    print(f"Yozildi: {path} ({len(names)} ism, o'g'il={male}, qiz={female})")


@cli
def build_main(args: argparse.Namespace) -> None:
    stats = build_username_candidates(
        source_path=Path(args.source),
        dest=Path(args.out),
        limit=args.limit,
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


def check_cli(args: argparse.Namespace) -> None:
    check_main(
        limit=args.limit,
        workers=args.workers,
        source=args.source,
        resume=args.resume,
        batch_size=getattr(args, "batch_size", 100),
    )


@cli
def probe_main(args: argparse.Namespace) -> None:
    scrape_limit = max(args.limit, 120)
    print(f"1/3 Scrape ({scrape_limit} ism)...")
    names = asyncio.run(
        scrape_ismlarim(limit=scrape_limit, fetch_details=True, workers=args.workers)
    )
    save_names(names)

    print("2/3 Username nomzodlari...")
    build_stats = build_username_candidates()
    print(json.dumps(build_stats, ensure_ascii=False, indent=2))

    print(f"3/3 Fragment + t.me tekshiruv (limit={args.limit})...")
    check_main(limit=args.limit, workers=12)


@cli
def main() -> None:
    parser = argparse.ArgumentParser(description="O'zbek ismlar — ismlarim.uz")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scrape = sub.add_parser("scrape", help="ismlarim.uz dan yig'ish")
    p_scrape.add_argument("--limit", type=int, default=None)
    p_scrape.add_argument("--no-details", action="store_true")
    p_scrape.add_argument("--workers", type=int, default=8)
    p_scrape.add_argument("--delay", type=float, default=0.15)
    p_scrape.add_argument("--out", type=str, default=str(NAMES_RAW_PATH))
    p_scrape.set_defaults(func=scrape_main)

    p_ic = sub.add_parser("scrape-ismlarcom", help="ismlar.com dan yig'ish")
    p_ic.add_argument("--limit", type=int, default=None)
    p_ic.add_argument("--no-details", action="store_true", help="faqat sitemap + harf gender")
    p_ic.add_argument(
        "--no-letters", action="store_true", help="harf sahifalarini o'tkazib yuborish"
    )
    p_ic.add_argument("--workers", type=int, default=8)
    p_ic.add_argument("--delay", type=float, default=0.12)
    p_ic.add_argument("--out", type=str, default=str(ISMLARCOM_NAMES_RAW_PATH))
    p_ic.set_defaults(func=scrape_ismlarcom_main)

    p_build_ic = sub.add_parser("build-ismlarcom", help="ismlar.com → username nomzodlari")
    p_build_ic.add_argument("--limit", type=int, default=None)
    p_build_ic.add_argument("--source", type=str, default=str(ISMLARCOM_NAMES_RAW_PATH))
    p_build_ic.add_argument("--out", type=str, default=str(ISMLARCOM_CANDIDATES_PATH))
    p_build_ic.set_defaults(func=build_ismlarcom_main)

    p_build_gram = sub.add_parser("build-gram", help="GRAM rebrand username ro'yxati (to'liq ~9k)")
    p_build_gram.set_defaults(func=build_gram_main)

    p_build_gram_p = sub.add_parser("build-gram-priority", help="GRAM ustuvor ro'yxat (~4k)")
    p_build_gram_p.set_defaults(func=build_gram_priority_main)

    p_build_cn = sub.add_parser("build-chinese", help="Xitoy top100k → pinyin @username")
    p_build_cn.add_argument("--source", type=str, default=str(CHINESE_TOP100K_PATH))
    p_build_cn.add_argument("--out", type=str, default=str(CHINESE_CANDIDATES_PATH))
    p_build_cn.add_argument("--limit", type=int, default=None)
    p_build_cn.set_defaults(func=build_chinese_main)

    p_build = sub.add_parser("build", help="username nomzodlari")
    p_build.add_argument("--limit", type=int, default=None)
    p_build.add_argument("--source", type=str, default=str(NAMES_RAW_PATH))
    p_build.add_argument("--out", type=str, default=str(CANDIDATES_PATH))
    p_build.set_defaults(func=build_main)

    p_check = sub.add_parser("check", help="Fragment + t.me")
    p_check.add_argument("--limit", type=int, default=100)
    p_check.add_argument("--workers", type=int, default=12)
    p_check.add_argument("--source", type=str, default=str(CANDIDATES_PATH))
    p_check.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_check.set_defaults(func=check_cli)

    p_check_ic = sub.add_parser("check-ismlarcom", help="ismlar.com Fragment + t.me")
    p_check_ic.add_argument("--limit", type=int, default=None)
    p_check_ic.add_argument("--workers", type=int, default=4)
    p_check_ic.add_argument(
        "--batch-size", type=int, default=100, help="Fragment batch (yangi HTTP client)"
    )
    p_check_ic.add_argument("--source", type=str, default=str(ISMLARCOM_CANDIDATES_PATH))
    p_check_ic.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_check_ic.set_defaults(func=check_ismlarcom_main)

    p_check_gram = sub.add_parser("check-gram", help="GRAM Fragment + t.me")
    p_check_gram.add_argument("--limit", type=int, default=None)
    p_check_gram.add_argument("--workers", type=int, default=4)
    p_check_gram.add_argument("--batch-size", type=int, default=100)
    p_check_gram.add_argument("--source", type=str, default=str(GRAM_CANDIDATES_PATH))
    p_check_gram.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_check_gram.set_defaults(func=check_gram_main)

    p_check_cn = sub.add_parser("check-chinese", help="Chinese pinyin Fragment tekshiruv")
    p_check_cn.add_argument("--limit", type=int, default=None)
    p_check_cn.add_argument("--workers", type=int, default=4)
    p_check_cn.add_argument("--batch-size", type=int, default=100)
    p_check_cn.add_argument("--source", type=str, default=str(CHINESE_CANDIDATES_PATH))
    p_check_cn.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_check_cn.set_defaults(func=check_chinese_main)

    p_full_ic = sub.add_parser("full-ismlarcom", help="ismlar.com Fragment + t.me + MTProto")
    p_full_ic.add_argument("--limit", type=int, default=None)
    p_full_ic.add_argument("--workers", type=int, default=4)
    p_full_ic.add_argument("--batch-size", type=int, default=100)
    p_full_ic.add_argument("--source", type=str, default=str(ISMLARCOM_CANDIDATES_PATH))
    p_full_ic.add_argument("--delay", type=float, default=0.5)
    p_full_ic.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_full_ic.set_defaults(func=full_ismlarcom_main)

    p_full_gram = sub.add_parser("full-gram", help="GRAM Fragment + t.me + MTProto")
    p_full_gram.add_argument("--limit", type=int, default=None)
    p_full_gram.add_argument("--workers", type=int, default=4)
    p_full_gram.add_argument("--batch-size", type=int, default=100)
    p_full_gram.add_argument("--source", type=str, default=str(GRAM_CANDIDATES_PATH))
    p_full_gram.add_argument("--delay", type=float, default=0.5)
    p_full_gram.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_full_gram.set_defaults(func=full_gram_main)

    p_probe = sub.add_parser("probe", help="scrape + build + tekshiruv")
    p_probe.add_argument("--limit", type=int, default=100)
    p_probe.add_argument("--workers", type=int, default=8)
    p_probe.set_defaults(func=probe_main)

    p_mtproto = sub.add_parser("mtproto", help="MTProto tasdiqlash (315 maybe_free)")
    p_mtproto.add_argument("--source", type=str, default=str(TME_MAYBE_PATH))
    p_mtproto.add_argument("--delay", type=float, default=None)
    p_mtproto.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_mtproto.set_defaults(func=mtproto_main)

    p_mtproto_ic = sub.add_parser("mtproto-ismlarcom", help="ismlar.com MTProto tasdiqlash")
    p_mtproto_ic.add_argument("--source", type=str, default=str(IC_TME_MAYBE_PATH))
    p_mtproto_ic.add_argument("--delay", type=float, default=0.5)
    p_mtproto_ic.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_mtproto_ic.set_defaults(func=mtproto_ismlarcom_main)

    p_mtproto_gram = sub.add_parser("mtproto-gram", help="GRAM MTProto tasdiqlash")
    p_mtproto_gram.add_argument("--source", type=str, default=str(GRAM_TME_MAYBE_PATH))
    p_mtproto_gram.add_argument("--delay", type=float, default=0.5)
    p_mtproto_gram.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    p_mtproto_gram.set_defaults(func=mtproto_gram_main)

    p_watch = sub.add_parser("watch", help="live progress")
    p_watch.add_argument("--interval", type=float, default=5.0)
    p_watch.add_argument("--source", type=str, default=str(CANDIDATES_PATH))
    p_watch.set_defaults(func=watch_main)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
