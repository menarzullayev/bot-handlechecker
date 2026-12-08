"""MTProto rate plan va namuna tanlash testlari."""

from __future__ import annotations

from handlechecker.modules.mtproto.application.filter import _select_rows, build_rate_plan


def test_build_rate_plan_daily_flood() -> None:
    stats = {
        "per_slot": {"1": {}, "2": {}},
        "flood_stop_triggered": True,
        "max_flood_wait_sec": 86_400,
        "min_checks_before_flood": 187,
        "source_total": 38_474,
    }
    plan = build_rate_plan(stats)
    assert plan["daily_limit_per_account"] == 187
    assert plan["delay_sec_per_account"] > 0
    assert plan["estimated_full_scan_days"] is not None


def test_build_rate_plan_small_probe_default() -> None:
    stats = {
        "per_slot": {"1": {}},
        "flood_stop_triggered": False,
        "max_flood_wait_sec": 0,
        "total_checked": 5,
        "source_total": 38_474,
    }
    plan = build_rate_plan(stats)
    assert plan["delay_sec_per_account"] == 0.5
    assert plan["estimated_checks_per_day"] > 0


def test_select_rows_random_sample() -> None:
    rows = [{"username": f"u{i}"} for i in range(100)]
    picked = _select_rows(rows, limit=10, random_sample=True)
    assert len(picked) == 10
