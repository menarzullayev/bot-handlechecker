"""ismlarim.uz ismlari → Telegram username nomzodlari."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from handlechecker.modules.words.domain.normalize import word_to_username_candidates
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR

NAMES_RAW_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_names.jsonl"
CANDIDATES_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_username_candidates.jsonl"
STATS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarim_candidates.stats.json"

ISMLARCOM_NAMES_RAW_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_names.jsonl"
ISMLARCOM_CANDIDATES_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_username_candidates.jsonl"
ISMLARCOM_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "ismlarcom_candidates.stats.json"

_PARENS_RE = re.compile(r"\s*\([^)]*\)")


def clean_display_name(name: str) -> str:
    """'Marhabo (Marxabo)' → 'Marhabo'; 'Muhammad / Muxammad' → 'Muhammad'."""
    text = name.strip()
    if "/" in text:
        text = text.split("/")[0].strip()
    text = _PARENS_RE.sub("", text).strip()
    return text or name.strip()


def save_names(names: list[Any], dest: Path | None = None) -> Path:
    dest = dest or NAMES_RAW_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8") as f:
        for item in names:
            f.write(json.dumps(item.to_dict(), ensure_ascii=False) + "\n")
    return dest


def load_names(path: Path | None = None) -> list[dict[str, Any]]:
    path = path or NAMES_RAW_PATH
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def build_username_candidates(
    names: list[dict[str, Any]] | None = None,
    *,
    source_path: Path | None = None,
    dest: Path | None = None,
    stats_path: Path | None = None,
    source_label: str | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    """Ismlardan username nomzodlari JSONL."""
    rows = names if names is not None else load_names(source_path)
    if limit is not None:
        rows = rows[:limit]

    dest = dest or CANDIDATES_PATH
    stats_path = stats_path or STATS_PATH
    dest.parent.mkdir(parents=True, exist_ok=True)

    written = 0
    with_username = 0
    seen_usernames: set[str] = set()

    with dest.open("w", encoding="utf-8") as out:
        for row in rows:
            name = clean_display_name(str(row.get("name") or row.get("slug") or ""))
            slug = str(row.get("slug") or "")
            views = int(row.get("views") or row.get("top100_rank") or 0)
            gender = row.get("gender") or "unknown"
            row_source = source_label or row.get("source") or "ismlarim.uz"

            candidates = word_to_username_candidates(name)
            if not candidates and slug:
                candidates = word_to_username_candidates(slug.replace("-", ""))

            if not candidates:
                continue
            with_username += 1

            for username in candidates:
                if username in seen_usernames:
                    continue
                seen_usernames.add(username)
                out_row = {
                    "name": name,
                    "slug": slug,
                    "gender": gender,
                    "views": views,
                    "username": username,
                    "source": row_source,
                }
                if row.get("top100_rank") is not None:
                    out_row["top100_rank"] = row["top100_rank"]
                out.write(json.dumps(out_row, ensure_ascii=False) + "\n")
                written += 1

    stats: dict[str, Any] = {
        "names_input": len(rows),
        "names_with_username": with_username,
        "username_candidates": written,
        "dest": str(dest),
        "limit": limit,
        "source": source_label,
    }
    stats_path.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats
