"""CLI output: the exact lines the commands print (before and after the Fluent change)."""

import sys
from types import SimpleNamespace
from typing import Any

import pytest

from handlechecker.runtime import telegram_cli, tme_cli, words_cli


def test_config_prints_settings_summary(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    fake = SimpleNamespace(
        telegram_api_id=0,
        telegram_api_hash="",
        telegram_configured=False,
        session_strings=lambda: ["a", "b"],
    )
    monkeypatch.setattr(telegram_cli, "get_settings", lambda: fake)
    telegram_cli.config_main()
    out = capsys.readouterr().out.splitlines()
    assert out[0] == "TELEGRAM_API_ID:  (yo'q)"
    assert out[2] == "telegram_configured: False"
    assert out[3] == "sessions: 2"


def test_saved_session_block(capsys: Any) -> None:
    telegram_cli._print_saved(
        {
            "slot": 3,
            "first_name": "Ali",
            "telegram_id": 7,
            "username": "ali",
            "phone": "+998",
            "session_file": "s.session",
        }
    )
    assert capsys.readouterr().out == (
        "\n✅ Session saqlandi\n"
        "   Slot:       3\n"
        "   User:       Ali (id=7)\n"
        "   Username:   @ali\n"
        "   Phone:      +998\n"
        "   Fayl:       s.session\n"
        "   .env:       HC_SESSION_3 yangilandi\n\n"
    )


def test_tme_filter_prints_stats_and_next_stage(
    monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    async def fake_run(**_: Any) -> dict[str, int]:
        return {"maybe_free_kept": 1000, "source_total": 4000, "taken_filtered": 2500}

    monkeypatch.setattr(tme_cli, "run_tme_filter", fake_run)
    monkeypatch.setattr(sys, "argv", ["tme-filter", "--workers", "4"])
    tme_cli.filter_main()
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "t.me filtr boshlandi (workers=4)..."
    assert "t.me band (chiqarildi): 2,500" in lines
    assert any(line.startswith("Stats: ") for line in lines)
    assert "Keyingi bosqich (maybe_free): 1,000 / 4,000 (25.0%)" in "\n".join(lines)


def test_words_smoke_prints_the_three_steps(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    monkeypatch.setattr(
        words_cli, "fetch_word_freq", lambda: {"word_count": 1500, "source_kind": "file"}
    )
    monkeypatch.setattr(words_cli, "load_word_freq", lambda: {"salom": 99, "xayr": 5, "x": 1})
    monkeypatch.setattr(words_cli, "build_username_candidates", lambda **_: {"dest": "d"})
    monkeypatch.setattr(sys, "argv", ["smoke", "--limit", "10"])
    words_cli.smoke_main()
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "1/3 word_freq yuklanmoqda..."
    assert lines[1] == "   ✓ 1,500 so'z (file)"
    assert lines[2] == "2/3 username nomzodlari (sample)..."
    assert lines[3].startswith("   ✓ top-20 dan ")
    assert lines[4] == "      salom (99) → @salom"
    assert lines[5] == "3/3 pipeline (limit=10)..."
    assert "Smoke test OK" in lines
    assert lines[-3].startswith("  raw:       ")


def test_words_build_prints_done_line(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    monkeypatch.setattr(
        words_cli, "fetch_word_freq", lambda: {"word_count": 7, "source_kind": "net"}
    )
    monkeypatch.setattr(words_cli, "build_username_candidates", lambda **_: {"dest": "out.jsonl"})
    monkeypatch.setattr(sys, "argv", ["build"])
    words_cli.build_main()
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "word_freq yuklanmoqda..."
    assert lines[1] == "  7 so'z (net)"
    assert lines[-1] == "Tayyor: out.jsonl"
