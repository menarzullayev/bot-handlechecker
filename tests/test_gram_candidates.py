"""GRAM username ro'yxati."""

from __future__ import annotations

from handlechecker.modules.names.domain.gram_candidates import (
    GRAM_ENTRIES,
    _generate_expanded_entries,
    build_gram_candidates,
    validate_username,
)


def test_all_entries_valid_telegram_username():
    bad = [e.username for e in GRAM_ENTRIES if not validate_username(e.username)]
    assert not bad, f"invalid: {bad}"


def test_no_duplicate_usernames():
    names = [e.username for e in GRAM_ENTRIES]
    assert len(names) == len(set(names))


def test_build_produces_large_candidate_set(tmp_path):
    dest = tmp_path / "gram.jsonl"
    stats = build_gram_candidates(dest=dest, stats_path=tmp_path / "stats.json")
    assert stats["username_candidates"] >= 400


def test_all_generated_valid():
    bad = [e.username for e in _generate_expanded_entries() if not validate_username(e.username)]
    assert not bad
