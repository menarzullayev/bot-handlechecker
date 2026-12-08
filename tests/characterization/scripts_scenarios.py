"""Characterization of the operator scripts' pure helpers (0008.17).

The scripts live in scripts/, so they are loaded by file path. Telegram, DNS and HTTP calls are
never made: only the helpers that are pure functions of their input are recorded.
"""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import Any

USERNAMES = [
    "ovozlist_bot",
    "tezkino",
    "platform_app",
    "rankwant",
    "a",
    "abcdefghijklmnopqrstuvwxyz0123456789",
]
NAMES_IN = ["Solvion", "KEP", "Robo", "Rankova Exchange", "Ovoz"]


def _load(dotted: str) -> ModuleType:
    return importlib.import_module(dotted)


def capture() -> dict[str, Any]:
    inv = _load("handlechecker.modules.checkers.application.check_invented_brands")
    rank = _load("handlechecker.modules.checkers.application.check_rank_brands")
    rankwant = _load("handlechecker.modules.checkers.application.check_rankwant_handles")
    ovoz = _load("handlechecker.modules.checkers.application.check_ovoz_usernames")
    tez = _load("handlechecker.modules.checkers.application.check_tezkino_usernames")
    plat = _load("handlechecker.modules.checkers.application.check_platform_usernames")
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
