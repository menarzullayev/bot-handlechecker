"""CLI: so'zlar bazasini yuklash va smoke test."""

from __future__ import annotations

import argparse
import json
import sys

from handlechecker.infrastructure.observability.cli import cli
from handlechecker.modules.words.application.pipeline import STATS_PATH, build_username_candidates
from handlechecker.modules.words.domain.normalize import word_to_username_candidates
from handlechecker.modules.words.infrastructure.fetch import (
    META_PATH,
    RAW_PATH,
    fetch_word_freq,
    load_word_freq,
)
from handlechecker.shared.i18n import t


@cli
def fetch_main() -> None:
    parser = argparse.ArgumentParser(description="word_freq.json ni data/raw/ ga yuklash")
    parser.add_argument("--no-hf", action="store_true", help="Faqat uzbek-text-tools paketi")
    args = parser.parse_args()
    meta = fetch_word_freq(try_hf=not args.no_hf)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


@cli
def build_main() -> None:
    parser = argparse.ArgumentParser(description="To'liq word_freq → username nomzodlari")
    parser.add_argument("--min-freq", type=int, default=1, help="Minimal chastota")
    args = parser.parse_args()

    print(t("words-meta-loading"))
    meta = fetch_word_freq()
    print(
        "  " + t("words-meta-count", count=f"{meta['word_count']:,}", kind=str(meta["source_kind"]))
    )

    print(t("words-candidates"))
    stats = build_username_candidates(min_freq=args.min_freq)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("\n" + t("words-done", dest=str(stats["dest"])))


@cli
def smoke_main() -> None:
    parser = argparse.ArgumentParser(description="So'zlar bazasi smoke test")
    parser.add_argument("--limit", type=int, default=50_000, help="Tekshiriladigan so'zlar")
    args = parser.parse_args()

    print(t("words-step1"))
    meta = fetch_word_freq()
    print(
        "   " + t("words-step1-ok", count=f"{meta['word_count']:,}", kind=str(meta["source_kind"]))
    )

    print(t("words-step2"))
    word_freq = load_word_freq()
    top = sorted(word_freq.items(), key=lambda kv: kv[1], reverse=True)[:20]
    samples = []
    for word, freq in top:
        cands = word_to_username_candidates(word)
        if cands:
            samples.append({"word": word, "freq": freq, "username": cands[0]})
    print("   " + t("words-step2-ok", count=str(len(samples))))
    for s in samples[:5]:
        print(
            "      "
            + t(
                "words-sample",
                word=str(s["word"]),
                freq=f"{s['freq']:,}",
                username=str(s["username"]),
            )
        )

    print(t("words-step3", limit=f"{args.limit:,}"))
    stats = build_username_candidates(limit=args.limit)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("\n" + t("words-smoke"))
    print("  " + t("words-raw", path=str(RAW_PATH)))
    print("  " + t("words-meta", path=str(META_PATH)))
    print("  " + t("words-stats", path=str(STATS_PATH)))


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
