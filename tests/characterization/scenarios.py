"""Characterization scenarios for the pure functions of handlechecker (0008.17).

Network, Telegram and file-system code is not exercised here. Each function below is called with
fixed inputs and its result is recorded. The golden file must match before and after the L3 move.
"""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any

from handlechecker.modules.mtproto.application.filter import build_rate_plan
from handlechecker.modules.names.application.pipeline import clean_display_name
from handlechecker.modules.names.domain.gram_candidates import validate_username
from handlechecker.modules.names.infrastructure.scrape import parse_sitemap_xml, slug_to_display
from handlechecker.modules.names.infrastructure.scrape_ismlarcom import (
    normalize_slug,
    parse_name_links,
    parse_sitemap_latin_slugs,
    slug_key,
)
from handlechecker.modules.tme.infrastructure.scrape import classify_tme_html
from handlechecker.modules.words.domain.normalize import word_to_username_candidates

WORDS = ["Salom", "o'g'il", "bo‘sh", "Xayr-xo'sh", "ab", "toshkent_2026", "   ", "Ўзбек"]
USERNAMES = ["abcde", "ab_cd", "1abcd", "a_b_c_d_e", "abcdefghijklmnopqrstuvwxyz012345", "Nope!"]
SLUGS = ["%D0%90%D0%B1%D0%B4%D1%83%D0%BB%D0%BB%D0%B0/", "ali-valiyev.", "  Nodira  "]
SITEMAP = (
    '<?xml version="1.0"?><urlset>'
    "<url><loc>https://example.org/ism/ali</loc></url>"
    "<url><loc>https://example.org/ism/gulnora-2</loc></url>"
    "</urlset>"
)
TME_FREE_HTML = "<html><head><title>Telegram: Contact @freeone</title></head><body></body></html>"
TME_TAKEN_HTML = (
    "<html><head><title>Telegram: Contact @taken</title></head>"
    '<body><div class="tgme_page_extra">@taken</div></body></html>'
)


def _plain(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return {k: _plain(v) for k, v in asdict(value).items()}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [_plain(v) for v in value]
        return sorted(items, key=repr) if isinstance(value, (set, frozenset)) else items
    return value


def capture() -> dict[str, Any]:
    return {
        "words": {w: word_to_username_candidates(w) for w in WORDS},
        "usernames": {u: validate_username(u) for u in USERNAMES},
        "display": {
            n: clean_display_name(n) for n in ["Marhabo (Marxabo)", "Muhammad / Muxammad", "  "]
        },
        "slug": {s: [normalize_slug(s), slug_key(s), slug_to_display(s)] for s in SLUGS},
        "sitemap_xml": parse_sitemap_xml(SITEMAP),
        "sitemap_latin": parse_sitemap_latin_slugs(SITEMAP),
        "name_links": parse_name_links('<a href="/ism/ali">Ali</a><a href="/ism/gul">G</a>'),
        "tme_free": _plain(classify_tme_html("freeone", TME_FREE_HTML, http_status=200)),
        "tme_taken": _plain(classify_tme_html("taken", TME_TAKEN_HTML, http_status=200)),
        "tme_missing": _plain(classify_tme_html("gone", "", http_status=404)),
        "rate_plan_flood": _plain(
            build_rate_plan(
                {
                    "per_slot": {"1": {"checks": 40}},
                    "flood_stop_triggered": True,
                    "max_flood_wait_sec": 90_000,
                    "min_checks_before_flood": 12,
                }
            )
        ),
        "rate_plan_empty": _plain(build_rate_plan({})),
    }
