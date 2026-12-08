"""CLI: so'zlar bazasini yuklash va smoke test."""

from __future__ import annotations

import argparse
import json
import sys

from handlechecker.modules.words.application.pipeline import STATS_PATH, build_username_candidates
from handlechecker.modules.words.domain.normalize import word_to_username_candidates
from handlechecker.modules.words.infrastructure.fetch import (
    META_PATH,
    RAW_PATH,
    fetch_word_freq,
    load_word_freq,
)


def fetch_main() -> None:
    parser = argparse.ArgumentParser(description="word_freq.json ni data/raw/ ga yuklash")
    parser.add_argument("--no-hf", action="store_true", help="Faqat uzbek-text-tools paketi")
    args = parser.parse_args()
    meta = fetch_word_freq(try_hf=not args.no_hf)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


def build_main() -> None:
    parser = argparse.ArgumentParser(description="To'liq word_freq → username nomzodlari")
    parser.add_argument("--min-freq", type=int, default=1, help="Minimal chastota")
    args = parser.parse_args()

    print("word_freq yuklanmoqda...")
    meta = fetch_word_freq()
    print(f"  {meta['word_count']:,} so'z ({meta['source_kind']})")

    print("username nomzodlari yozilmoqda...")
    stats = build_username_candidates(min_freq=args.min_freq)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"\nTayyor: {stats['dest']}")


def smoke_main() -> None:
    parser = argparse.ArgumentParser(description="So'zlar bazasi smoke test")
    parser.add_argument("--limit", type=int, default=50_000, help="Tekshiriladigan so'zlar")
    args = parser.parse_args()

    print("1/3 word_freq yuklanmoqda...")
    meta = fetch_word_freq()
    print(f"   ✓ {meta['word_count']:,} so'z ({meta['source_kind']})")

    print("2/3 username nomzodlari (sample)...")
    word_freq = load_word_freq()
    top = sorted(word_freq.items(), key=lambda kv: kv[1], reverse=True)[:20]
    samples = []
    for word, freq in top:
        cands = word_to_username_candidates(word)
        if cands:
            samples.append({"word": word, "freq": freq, "username": cands[0]})
    print(f"   ✓ top-20 dan {len(samples)} ta username mos keldi")
    for s in samples[:5]:
        print(f"      {s['word']} ({s['freq']:,}) → @{s['username']}")

    print(f"3/3 pipeline (limit={args.limit:,})...")
    stats = build_username_candidates(limit=args.limit)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("\nSmoke test OK")
    print(f"  raw:       {RAW_PATH}")
    print(f"  meta:      {META_PATH}")
    print(f"  stats:     {STATS_PATH}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "smoke"
    if cmd == "fetch":
        sys.argv = [sys.argv[0], *sys.argv[2:]]
        fetch_main()
    elif cmd == "build":
        sys.argv = [sys.argv[0], *sys.argv[2:]]
        build_main()
    else:
        sys.argv = [sys.argv[0], *sys.argv[2:]]
        smoke_main()
