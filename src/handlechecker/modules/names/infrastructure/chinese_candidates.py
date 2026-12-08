"""Xitoy ismlari (pinyin) → Telegram username nomzodlari."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR

CHINESE_TOP100K_PATH = DEFAULT_DATA_DIR / "processed" / "chinese_names_top100k.jsonl"
CHINESE_CANDIDATES_PATH = DEFAULT_DATA_DIR / "processed" / "chinese_username_candidates.jsonl"
CHINESE_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "chinese_candidates.stats.json"

_USERNAME_RE = re.compile(r"^[a-z][a-z0-9_]{3,30}[a-z0-9]$")


def _pypinyin() -> tuple[Any, Any]:
    try:
        from pypinyin import Style, lazy_pinyin
    except ImportError as exc:
        raise RuntimeError("pypinyin kerak: pip install pypinyin") from exc
    return lazy_pinyin, Style


def name_to_username_variants(surname: str, given_name: str) -> list[str]:
    """Familiya + ismdan 1..3 ta @username variant (pinyin, tonsiz)."""
    lazy_pinyin, Style = _pypinyin()  # noqa: N806 - library class name
    py_s = "".join(lazy_pinyin(surname, style=Style.NORMAL)).lower()
    py_g = "".join(lazy_pinyin(given_name, style=Style.NORMAL)).lower()

    raw = [
        re.sub(r"[^a-z0-9]", "", py_s + py_g),
        re.sub(r"[^a-z0-9_]", "", f"{py_s}_{py_g}"),
        re.sub(r"[^a-z0-9]", "", py_g),
    ]
    out: list[str] = []
    seen: set[str] = set()
    for v in raw:
        if 5 <= len(v) <= 32 and _USERNAME_RE.match(v) and v not in seen:
            seen.add(v)
            out.append(v)
    return out


def build_chinese_candidates(
    *,
    source: Path | None = None,
    dest: Path | None = None,
    stats_path: Path | None = None,
    limit: int | None = None,
) -> dict[str, int | str]:
    src = source or CHINESE_TOP100K_PATH
    out_path = dest or CHINESE_CANDIDATES_PATH
    stats_dest = stats_path or CHINESE_STATS_PATH

    if not src.is_file():
        raise FileNotFoundError(f"Top100k topilmadi: {src}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    seen_usernames: set[str] = set()
    names_in = 0
    names_with_username = 0
    written = 0

    with src.open(encoding="utf-8") as inf, out_path.open("w", encoding="utf-8") as out:
        for line in inf:
            if limit is not None and names_in >= limit:
                break
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            names_in += 1
            surname = str(row.get("surname") or "")
            given = str(row.get("given_name") or "")
            if not surname or not given:
                continue

            variants = name_to_username_variants(surname, given)
            if not variants:
                continue
            names_with_username += 1

            for username in variants:
                if username in seen_usernames:
                    continue
                seen_usernames.add(username)
                out.write(
                    json.dumps(
                        {
                            "name": row.get("name"),
                            "surname": surname,
                            "given_name": given,
                            "rank": row.get("rank"),
                            "popularity_score": row.get("popularity_score"),
                            "username": username,
                            "pinyin_variant": username,
                            "source": "chinese-top100k",
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                written += 1

    stats: dict[str, int | str] = {
        "names_input": names_in,
        "names_with_username": names_with_username,
        "username_candidates": written,
        "unique_usernames": written,
        "source": str(src),
        "dest": str(out_path),
        "limit": limit if limit is not None else "all",
    }
    stats_dest.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats
