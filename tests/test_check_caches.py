"""Every method of the MTProto and t.me check caches on the configured database (0008.45)."""

from pathlib import Path

from handlechecker.modules.mtproto.infrastructure.cache import MtprotoCache
from handlechecker.modules.mtproto.infrastructure.check import MtprotoResult, MtprotoStatus
from handlechecker.modules.tme.infrastructure.cache import TmeCache
from handlechecker.modules.tme.infrastructure.scrape import TmeResult, TmeStatus
from handlechecker.shared.infrastructure import dbsync


def test_mtproto_cache_round_trip(tmp_path: Path) -> None:
    cache = MtprotoCache(tmp_path / "mt.sqlite")
    assert cache.count() == 0
    cache.put_many([])  # nothing to write is a no-op
    free = MtprotoResult(
        username="abcde",
        status=MtprotoStatus.AVAILABLE,
        available=True,
        slot=2,
        latency_ms=12.5,
    )
    bad = MtprotoResult(
        username="fghij",
        status=MtprotoStatus.ERROR,
        available=None,
        slot=0,
        latency_ms=0.0,
        error="boom",
        error_code="E1",
    )
    cache.put_many([free, bad])
    assert cache.known_usernames() == {"abcde", "fghij"}
    got = cache.get("abcde")
    assert got is not None
    assert got.available is True
    assert got.slot == 2
    assert cache.get("nobody") is None
    other = cache.get("fghij")
    assert other is not None
    assert other.available is None
    assert cache.count() == 2
    assert sum(n for _, n in cache.status_counts()) == 2
    dbsync.reset_engines()


def test_tme_cache_round_trip(tmp_path: Path) -> None:
    cache = TmeCache(tmp_path / "tme.sqlite")
    cache.put_many([])
    result = TmeResult(
        username="abcde",
        status=TmeStatus.MAYBE_FREE,
        og_title="Ogi",
        page_title="Sahifa",
        page_extra=None,
        http_status=200,
        error=None,
    )
    cache.put_many([result])
    assert cache.known_usernames() == {"abcde"}
    got = cache.get("abcde")
    assert got is not None
    assert got.og_title == "Ogi"
    assert cache.get("nobody") is None
    assert cache.count_checked() == 1
    assert cache.status_counts() == [(TmeStatus.MAYBE_FREE.value, 1)]
    cache.commit()
    cache.close()
    dbsync.reset_engines()


def test_fragment_cache_round_trip(tmp_path: Path) -> None:
    from handlechecker.modules.fragment.infrastructure.cache import FragmentCache
    from handlechecker.modules.fragment.infrastructure.scrape import FragmentResult, FragmentStatus
    from handlechecker.runtime import fragment_cli

    cache = FragmentCache(tmp_path / "fr.sqlite")
    cache.put_many([])
    cache.put(FragmentResult(username="abcde", status=FragmentStatus.UNLISTED, min_bid_ton="5"))
    cache.put_many(
        [
            FragmentResult(username="fghij", status=FragmentStatus.TAKEN, http_status=200),
            FragmentResult(username="klmno", status=FragmentStatus.TAKEN, error="x"),
        ]
    )
    got = cache.get("abcde")
    assert got is not None
    assert got.min_bid_ton == "5"
    assert cache.get("nobody") is None
    assert cache.known_usernames() == {"abcde", "fghij", "klmno"}
    assert cache.total() == 3
    assert cache.count_by_status() == {"taken": 2, "unlisted": 1}
    cache.commit()
    assert fragment_cli._count_covered(tmp_path / "fr.sqlite", {"abcde", "zzzzz"}) == 1
    assert fragment_cli._read_progress(tmp_path / "fr.sqlite") == (
        3,
        [("taken", 2), ("unlisted", 1)],
    )
    cache.close()
    dbsync.reset_engines()


def test_watch_snapshots_read_the_caches(tmp_path: Path) -> None:
    from handlechecker.runtime import mtproto_cli, tme_cli

    assert mtproto_cli.snapshot(tmp_path / "mt.sqlite") == (0, [])
    assert tme_cli.snapshot(tmp_path / "tme.sqlite") == (0, [])
    dbsync.reset_engines()
