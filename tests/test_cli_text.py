"""CLI texts: the Uzbek output is byte-for-byte the pre-Fluent output; the locales share keys."""

from pathlib import Path

import pytest
from fluent.syntax import FluentParser
from fluent.syntax import ast as fa

from handlechecker.shared.i18n import DEFAULT, LOCALES, t

LOCALE_DIR = (
    Path(__file__).resolve().parents[1] / "src" / "handlechecker" / "shared" / "i18n" / "locales"
)

# (key, args, text the code printed before the Fluent change, indent the caller adds)
CASES: list[tuple[str, dict[str, str], str]] = [
    ("tg-api-id", {"value": "(yo'q)"}, "TELEGRAM_API_ID:  (yo'q)"),
    ("tg-configured", {"value": "True"}, "telegram_configured: True"),
    ("tg-sessions", {"count": "2"}, "sessions: 2"),
    ("tg-session-saved", {}, "✅ Session saqlandi"),
    ("tg-slot", {"value": "3"}, "Slot:       3"),
    ("tg-user", {"name": "Ali", "id": "7"}, "User:       Ali (id=7)"),
    ("tg-username", {"value": "ali"}, "Username:   @ali"),
    ("tg-phone", {"value": "+998"}, "Phone:      +998"),
    ("tg-file", {"value": "a.session"}, "Fayl:       a.session"),
    ("tg-env", {"slot": "3"}, ".env:       HC_SESSION_3 yangilandi"),
    ("tme-start", {"workers": "8"}, "t.me filtr boshlandi (workers=8)..."),
    ("tme-removed", {"count": "12,345"}, "t.me band (chiqarildi): 12,345"),
    ("tme-stats", {"path": "s.json"}, "Stats: s.json"),
    ("tme-live", {}, "t.me skaner — live"),
    ("tme-job", {"state": t("state-running")}, "Jarayon:   ✅ ishlayapti"),
    ("tme-job", {"state": t("state-stopped")}, "Jarayon:   ⏹ to‘xtagan"),
    (
        "tme-progress",
        {"checked": "10", "total": "20", "pct": "50.00"},
        "Progress:  10 / 20  (50.00%)",
    ),
    ("tme-bar", {"bar": "####"}, "[####]"),
    ("tme-rate", {"rate": "3.5", "eta": "4"}, "Tezlik:    3.5/s  |  ETA: ~4 min"),
    ("tme-maybe", {"maybe": "1", "taken": "2"}, "maybe_free: 1  |  taken: 2"),
    ("tme-tick", {"time": "12:00:00"}, "12:00:00  (Ctrl+C)"),
    ("tme-stopped", {}, "To‘xtatildi."),
    ("words-meta-loading", {}, "word_freq yuklanmoqda..."),
    ("words-meta-count", {"count": "1,000", "kind": "file"}, "1,000 so'z (file)"),
    ("words-candidates", {}, "username nomzodlari yozilmoqda..."),
    ("words-done", {"dest": "out.jsonl"}, "Tayyor: out.jsonl"),
    ("words-step1", {}, "1/3 word_freq yuklanmoqda..."),
    ("words-step1-ok", {"count": "5", "kind": "file"}, "✓ 5 so'z (file)"),
    ("words-step2", {}, "2/3 username nomzodlari (sample)..."),
    ("words-step2-ok", {"count": "3"}, "✓ top-20 dan 3 ta username mos keldi"),
    (
        "words-sample",
        {"word": "salom", "freq": "99", "username": "salom_uz"},
        "salom (99) → @salom_uz",
    ),
    ("words-step3", {"limit": "100"}, "3/3 pipeline (limit=100)..."),
    ("words-smoke", {}, "Smoke test OK"),
    ("words-raw", {"path": "raw.txt"}, "raw:       raw.txt"),
    ("words-meta", {"path": "meta.json"}, "meta:      meta.json"),
    ("words-stats", {"path": "stats.json"}, "stats:     stats.json"),
]


@pytest.mark.parametrize(("key", "args", "expected"), CASES)
def test_uzbek_text_is_unchanged(key: str, args: dict[str, str], expected: str) -> None:
    assert t(key, **args) == expected


def _keys_and_variables(lang: str) -> dict[str, set[str]]:
    resource = FluentParser().parse((LOCALE_DIR / lang / "cli.ftl").read_text(encoding="utf-8"))
    assert not [e for e in resource.body if isinstance(e, fa.Junk)], lang
    out: dict[str, set[str]] = {}
    for entry in resource.body:
        if isinstance(entry, fa.Message) and entry.value is not None:
            names = {
                el.expression.id.name
                for el in entry.value.elements
                if isinstance(el, fa.Placeable) and isinstance(el.expression, fa.VariableReference)
            }
            out[entry.id.name] = names
    return out


def test_locales_share_keys_and_variables() -> None:
    base = _keys_and_variables(DEFAULT)
    for lang in LOCALES:
        assert _keys_and_variables(lang) == base, lang


def test_unknown_language_uses_default() -> None:
    assert t("tme-stopped", lang="xx") == t("tme-stopped", DEFAULT)


def test_missing_key_raises() -> None:
    with pytest.raises(KeyError):
        t("no-such-key")


def test_non_default_language_is_used() -> None:
    assert t("tme-stopped", lang="en") == "Stopped."
    assert any("Ѐ" <= ch <= "ӿ" for ch in t("tme-stopped", lang="ru"))
