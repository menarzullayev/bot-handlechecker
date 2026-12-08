"""Raw word_freq → username nomzodlari ro'yxati."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from handlechecker.modules.words.domain.normalize import word_to_username_candidates
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR, load_word_freq

CANDIDATES_PATH = DEFAULT_DATA_DIR / "processed" / "username_candidates.jsonl"
STATS_PATH = DEFAULT_DATA_DIR / "processed" / "username_candidates.stats.json"


def build_username_candidates(
    *,
    word_freq: dict[str, int] | None = None,
    min_freq: int = 1,
    limit: int | None = None,
    dest: Path | None = None,
) -> dict[str, Any]:
    """word_freq dan username nomzodlarini JSONL ga yozadi."""
    word_freq = word_freq if word_freq is not None else load_word_freq()
    dest = dest or CANDIDATES_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    total_words = 0
    with_candidates = 0
    total_candidates = 0
    written = 0

    items = sorted(word_freq.items(), key=lambda kv: kv[1], reverse=True)
    if limit is not None:
        items = items[:limit]

    with dest.open("w", encoding="utf-8") as out:
        for word, freq in items:
            if freq < min_freq:
                continue
            total_words += 1
            candidates = word_to_username_candidates(word)
            if not candidates:
                continue
            with_candidates += 1
            for username in candidates:
                total_candidates += 1
                row = {"word": word, "freq": freq, "username": username}
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                written += 1

    stats: dict[str, Any] = {
        "source_words_scanned": total_words,
        "words_with_username": with_candidates,
        "username_candidates": total_candidates,
        "jsonl_lines": written,
        "dest": str(dest),
        "min_freq": min_freq,
        "limit": limit,
    }
    STATS_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_PATH.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats
