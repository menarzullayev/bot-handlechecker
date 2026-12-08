"""Characterization of the operator scripts' pure helpers (0008.17).

The scripts live in scripts/, so they are loaded by file path. Telegram, DNS and HTTP calls are
never made: only the helpers that are pure functions of their input are recorded.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
USERNAMES = [
    "ovozlist_bot",
    "tezkino",
    "platform_app",
    "rankwant",
    "a",
    "abcdefghijklmnopqrstuvwxyz0123456789",
]
NAMES_IN = ["Solvion", "KEP", "Robo", "Rankova Exchange", "Ovoz"]


def _load(relative: str) -> ModuleType:
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def capture() -> dict[str, Any]:
    inv = _load("scripts/checkers/check_invented_brands.py")
    rank = _load("scripts/checkers/check_rank_brands.py")
    rankwant = _load("scripts/checkers/check_rankwant_handles.py")
    ovoz = _load("scripts/checkers/check_ovoz_usernames.py")
    tez = _load("scripts/checkers/check_tezkino_usernames.py")
    plat = _load("scripts/checkers/check_platform_usernames.py")
    return {
        "invented_slug": {n: inv.slug(n) for n in NAMES_IN},
        "invented_coin_slug": {n: inv.coin_slug(n) for n in NAMES_IN},
        "invented_short_coin_slug": {n: inv.short_coin_slug(n) for n in NAMES_IN},
        "invented_tg_valid": {u: inv.tg_valid(u) for u in USERNAMES},
        "rank_coin_slug": {n: rank.coin_slug(n) for n in NAMES_IN},
        "rank_tg_valid": {u: rank.tg_valid(u) for u in USERNAMES},
        "rankwant_tg_valid": {u: rankwant.tg_valid(u) for u in USERNAMES},
        "ovoz_brand_score": {u: list(ovoz.brand_score(u)) for u in USERNAMES},
        "tezkino_brand_score": {u: list(tez.brand_score(u)) for u in USERNAMES},
        "platform_brand_score": {u: list(plat.brand_score(u)) for u in USERNAMES},
    }
