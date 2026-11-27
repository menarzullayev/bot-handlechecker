"""O'zbek so'z → Telegram username nomzodlari."""

from __future__ import annotations

import re

# Telegram: 5–32, a-z, 0-9, _ ; case-insensitive
_APOSTROPHE = re.compile(r"['ʻʼ`´]")
_LATIN_WORD = re.compile(r"^[a-z][a-z0-9_]{3,30}[a-z0-9]$")


def _strip_apostrophes(word: str) -> str:
    return _APOSTROPHE.sub("", word)


def word_to_username_candidates(word: str) -> list[str]:
    """
    Bitta so'zdan 0..N ta username nomzod qaytaradi.

    Hozircha: kichik harf, apostrof olib tashlash, faqat [a-z0-9_].
    """
    w = word.strip().lower()
    if not w:
        return []

    candidates: list[str] = []

    for variant in (w, _strip_apostrophes(w)):
        cleaned = re.sub(r"[^a-z0-9_]", "", variant)
        if 5 <= len(cleaned) <= 32 and _LATIN_WORD.match(cleaned):
            candidates.append(cleaned)

    # Dublikat, tartib saqlangan
    seen: set[str] = set()
    out: list[str] = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            out.append(c)
    return out
