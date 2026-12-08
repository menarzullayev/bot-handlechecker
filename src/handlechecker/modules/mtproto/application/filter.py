"""tme_maybe_free.jsonl → MTProto account.checkUsername filtr."""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import json
import random
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from handlechecker.modules.mtproto.infrastructure.cache import DEFAULT_DB_PATH, MtprotoCache
from handlechecker.modules.mtproto.infrastructure.check import (
    MtprotoResult,
    MtprotoStatus,
    check_username_mtproto,
)
from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure.config import get_settings

DEFAULT_SOURCE = DEFAULT_DATA_DIR / "processed" / "tme_maybe_free.jsonl"
FREE_PATH = DEFAULT_DATA_DIR / "processed" / "mtproto_confirmed_free.jsonl"
TAKEN_PATH = DEFAULT_DATA_DIR / "processed" / "mtproto_taken.jsonl"
ERRORS_PATH = DEFAULT_DATA_DIR / "processed" / "mtproto_errors.jsonl"
PROBE_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "mtproto_probe.stats.json"
FILTER_STATS_PATH = DEFAULT_DATA_DIR / "processed" / "mtproto_filter.stats.json"
RATE_PLAN_PATH = DEFAULT_DATA_DIR / "processed" / "mtproto_rate_plan.json"

DEFAULT_PROBE_LIMIT = 1000
DEFAULT_FLOOD_STOP_SEC = 30


def _pyrogram() -> Any:
    try:
        return importlib.import_module("pyrogram")
    except ImportError as exc:
        raise RuntimeError("kurigram/pyrogram o'rnatilmagan: pip install -e '.[telegram]'") from exc


def _errors() -> Any:
    return importlib.import_module("pyrogram.errors")


def _load_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _make_client(slot: int, session_string: str) -> Any:
    settings = get_settings()
    if not settings.telegram_configured:
        raise RuntimeError("TELEGRAM_API_ID / TELEGRAM_API_HASH .env da sozlang")
    pyrogram = _pyrogram()
    return pyrogram.Client(
        name=f"hc_mtproto_{slot}",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=session_string,
        in_memory=True,
    )


@dataclass
class SlotState:
    slot: int
    client: Any
    checks: int = 0
    parked_until: float = 0.0
    floods: list[dict[str, float | int]] = field(default_factory=list)


@dataclass
class RunContext:
    probe_mode: bool
    flood_stop_sec: int
    delay_sec: float
    stop_event: asyncio.Event
    slot_states: dict[int, SlotState]
    per_slot_checks: Counter[int]
    flood_events: list[dict[str, Any]]
    stopped_reason: str | None = None


def build_rate_plan(probe_stats: dict[str, Any]) -> dict[str, Any]:
    per_slot = probe_stats.get("per_slot", {})
    flood_stop = bool(probe_stats.get("flood_stop_triggered"))
    max_flood = float(probe_stats.get("max_flood_wait_sec") or 0)
    min_checks_before_flood = probe_stats.get("min_checks_before_flood")

    daily_limit: int | None = None
    delay_sec = 0.0

    if flood_stop and max_flood >= 86_400:
        if min_checks_before_flood:
            daily_limit = int(min_checks_before_flood)
        delay_sec = 86_400 / max(daily_limit or 200, 1)
    elif flood_stop and max_flood >= DEFAULT_FLOOD_STOP_SEC:
        if min_checks_before_flood:
            # Rotation bilan ishlash: taxminan flood oldidan o'rtacha tezlikning 80%
            delay_sec = max(max_flood / max(int(min_checks_before_flood), 1) * 0.8, 0.25)
        else:
            delay_sec = 1.0
    elif probe_stats.get("total_checked", 0) >= 100:
        delay_sec = 0.5
    else:
        # Kichik probe — to'liq skan uchun ehtiyotkor default
        delay_sec = 0.5

    accounts = max(len(per_slot), 1)
    total = int(probe_stats.get("source_sample") or probe_stats.get("source_total") or 38_474)

    if daily_limit:
        checks_per_day = daily_limit * accounts
    elif delay_sec > 0:
        checks_per_day = int(accounts * (86400 / delay_sec) * 0.7)
    else:
        checks_per_day = accounts * 5_000

    eta_days = total / checks_per_day if checks_per_day > 0 else None

    return {
        "derived_from": "probe",
        "daily_limit_per_account": daily_limit,
        "delay_sec_per_account": round(delay_sec, 3),
        "flood_stop_triggered": flood_stop,
        "max_flood_wait_sec": max_flood,
        "min_checks_before_flood": min_checks_before_flood,
        "estimated_checks_per_day": int(checks_per_day),
        "estimated_full_scan_days": round(eta_days, 1) if eta_days else None,
    }


def load_rate_plan() -> dict[str, Any] | None:
    if not RATE_PLAN_PATH.is_file():
        return None
    plan: dict[str, Any] = json.loads(RATE_PLAN_PATH.read_text(encoding="utf-8"))
    return plan


async def _writer(
    write_queue: asyncio.Queue[MtprotoResult | None],
    cache: MtprotoCache,
    *,
    batch_size: int = 200,
) -> None:
    batch: list[MtprotoResult] = []
    while True:
        try:
            item = await asyncio.wait_for(write_queue.get(), timeout=0.25)
        except TimeoutError:
            if batch:
                await asyncio.to_thread(cache.put_many, batch)
                await asyncio.to_thread(cache.commit)
                batch = []
            continue
        try:
            if item is None:
                if batch:
                    await asyncio.to_thread(cache.put_many, batch)
                    await asyncio.to_thread(cache.commit)
                return
            batch.append(item)
            if len(batch) >= batch_size:
                await asyncio.to_thread(cache.put_many, batch)
                await asyncio.to_thread(cache.commit)
                batch = []
        finally:
            write_queue.task_done()


async def _slot_worker(
    state: SlotState,
    work_queue: asyncio.Queue[str | None],
    write_queue: asyncio.Queue[MtprotoResult | None],
    ctx: RunContext,
) -> None:
    errors = _errors()
    while True:
        if ctx.stop_event.is_set():
            return

        if time.time() < state.parked_until:
            await asyncio.sleep(0.2)
            continue

        username = await work_queue.get()
        try:
            if username is None:
                return
            if ctx.stop_event.is_set():
                return

            if ctx.delay_sec > 0:
                await asyncio.sleep(ctx.delay_sec)

            try:
                result = await check_username_mtproto(state.client, username, slot=state.slot)
            except errors.FloodWait as exc:
                wait_sec = int(getattr(exc, "value", getattr(exc, "x", 0)) or 0)
                state.floods.append({"wait_sec": wait_sec, "after_checks": state.checks})
                ctx.flood_events.append(
                    {
                        "slot": state.slot,
                        "wait_sec": wait_sec,
                        "after_checks": state.checks,
                        "username": username,
                    }
                )
                if ctx.probe_mode and wait_sec >= ctx.flood_stop_sec:
                    ctx.stopped_reason = (
                        f"slot {state.slot} FloodWait {wait_sec}s (≥{ctx.flood_stop_sec}s)"
                    )
                    ctx.stop_event.set()
                    return
                state.parked_until = time.time() + wait_sec
                await work_queue.put(username)
                continue

            state.checks += 1
            ctx.per_slot_checks[state.slot] += 1
            await write_queue.put(result)
        finally:
            work_queue.task_done()


async def _run_pool(
    *,
    todo: list[str],
    sessions: list[tuple[int, str]],
    ctx: RunContext,
    cache: MtprotoCache,
) -> None:
    work_queue: asyncio.Queue[str | None] = asyncio.Queue()
    write_queue: asyncio.Queue[MtprotoResult | None] = asyncio.Queue()

    for username in todo:
        work_queue.put_nowait(username)

    slot_states: list[SlotState] = []
    for slot, session_string in sessions:
        client = _make_client(slot, session_string)
        await client.start()
        state = SlotState(slot=slot, client=client)
        slot_states.append(state)
        ctx.slot_states[slot] = state

    writer_task = asyncio.create_task(_writer(write_queue, cache))
    workers = [
        asyncio.create_task(_slot_worker(state, work_queue, write_queue, ctx))
        for state in slot_states
    ]

    wait_done = asyncio.create_task(work_queue.join())
    wait_stop = asyncio.create_task(ctx.stop_event.wait())
    try:
        done, _ = await asyncio.wait({wait_done, wait_stop}, return_when=asyncio.FIRST_COMPLETED)
        if wait_stop in done and ctx.stop_event.is_set():
            while True:
                try:
                    work_queue.get_nowait()
                except asyncio.QueueEmpty:
                    break
                else:
                    work_queue.task_done()
    finally:
        wait_done.cancel()
        wait_stop.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await wait_done
            await wait_stop

        for _ in workers:
            await work_queue.put(None)
        await work_queue.join()
        await asyncio.gather(*workers, return_exceptions=True)
        await write_queue.put(None)
        await write_queue.join()
        await writer_task
        for state in slot_states:
            with contextlib.suppress(Exception):
                await state.client.stop()


def _select_rows(
    rows: list[dict[str, Any]],
    *,
    limit: int | None,
    random_sample: bool,
) -> list[dict[str, Any]]:
    if limit is None:
        return rows
    if random_sample and len(rows) > limit:
        return random.sample(rows, limit)
    return rows[:limit]


def _export_jsonl(
    rows: list[dict[str, Any]],
    cache: MtprotoCache,
    *,
    free_dest: Path = FREE_PATH,
    taken_dest: Path = TAKEN_PATH,
    errors_dest: Path = ERRORS_PATH,
) -> dict[str, Any]:
    free_rows: list[dict[str, Any]] = []
    taken_rows: list[dict[str, Any]] = []
    error_rows: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()

    for row in rows:
        username = row["username"]
        result = cache.get(username)
        if result is None:
            continue
        counts[result.status.value] += 1
        enriched = {
            **row,
            "mtproto_status": result.status.value,
            "mtproto_available": result.available,
            "mtproto_slot": result.slot,
            "mtproto_latency_ms": round(result.latency_ms, 1),
            "mtproto_error": result.error,
            "mtproto_error_code": result.error_code,
        }
        if result.status == MtprotoStatus.AVAILABLE:
            free_rows.append(enriched)
        elif result.status == MtprotoStatus.TAKEN:
            taken_rows.append(enriched)
        else:
            error_rows.append(enriched)

    free_dest.parent.mkdir(parents=True, exist_ok=True)
    with free_dest.open("w", encoding="utf-8") as out:
        for row in free_rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    with taken_dest.open("w", encoding="utf-8") as out:
        for row in taken_rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    with errors_dest.open("w", encoding="utf-8") as out:
        for row in error_rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    return {
        "available": len(free_rows),
        "taken": len(taken_rows),
        "errors": len(error_rows),
        "by_status": dict(counts),
    }


async def run_mtproto_probe(
    *,
    source: Path | None = None,
    limit: int = DEFAULT_PROBE_LIMIT,
    resume: bool = True,
    flood_stop_sec: int = DEFAULT_FLOOD_STOP_SEC,
) -> dict[str, Any]:
    source = source or DEFAULT_SOURCE
    rows = _load_rows(source)
    sample_rows = _select_rows(rows, limit=limit, random_sample=True)

    cache = MtprotoCache()
    known = cache.known_usernames() if resume else set()
    todo = [row["username"] for row in sample_rows if row["username"] not in known]

    sessions = load_sessions_with_slots()
    if not sessions:
        raise RuntimeError("Session topilmadi — avval hc-auth-session qr")

    ctx = RunContext(
        probe_mode=True,
        flood_stop_sec=flood_stop_sec,
        delay_sec=0.0,
        stop_event=asyncio.Event(),
        slot_states={},
        per_slot_checks=Counter(),
        flood_events=[],
    )

    started = time.time()
    await _run_pool(todo=todo, sessions=sessions, ctx=ctx, cache=cache)

    elapsed = time.time() - started
    per_slot_stats: dict[str, Any] = {}
    min_checks_before_flood: int | None = None
    max_flood = 0.0
    for slot, state in ctx.slot_states.items():
        per_slot_stats[str(slot)] = {
            "checks": state.checks,
            "floods": state.floods,
            "parked": state.parked_until > time.time(),
        }
        for flood in state.floods:
            wait_sec = int(flood["wait_sec"])
            max_flood = max(max_flood, wait_sec)
            after = int(flood["after_checks"])
            if min_checks_before_flood is None or after < min_checks_before_flood:
                min_checks_before_flood = after

    export = _export_jsonl(sample_rows, cache)
    cache.close()

    stats = {
        "mode": "probe",
        "source": str(source),
        "source_total": len(rows),
        "source_sample": len(sample_rows),
        "newly_checked": len(todo),
        "elapsed_sec": round(elapsed, 1),
        "workers": len(sessions),
        "flood_stop_sec": flood_stop_sec,
        "flood_stop_triggered": ctx.stop_event.is_set(),
        "stopped_reason": ctx.stopped_reason,
        "max_flood_wait_sec": max_flood,
        "min_checks_before_flood": min_checks_before_flood,
        "flood_events": ctx.flood_events,
        "per_slot": per_slot_stats,
        "per_slot_checks": dict(ctx.per_slot_checks),
        **export,
        "free_dest": str(FREE_PATH),
        "taken_dest": str(TAKEN_PATH),
        "errors_dest": str(ERRORS_PATH),
        "cache_db": str(DEFAULT_DB_PATH),
    }

    rate_plan = build_rate_plan(stats)
    stats["rate_plan"] = rate_plan
    PROBE_STATS_PATH.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    RATE_PLAN_PATH.write_text(
        json.dumps(rate_plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return stats


async def run_mtproto_filter(
    *,
    source: Path | None = None,
    resume: bool = True,
    delay_sec: float | None = None,
    daily_limit_per_account: int | None = None,
    free_dest: Path | None = None,
    taken_dest: Path | None = None,
    errors_dest: Path | None = None,
    stats_dest: Path | None = None,
) -> dict[str, Any]:
    source = source or DEFAULT_SOURCE
    rows = _load_rows(source)

    rate_plan = load_rate_plan() or {}
    effective_delay = delay_sec
    if effective_delay is None:
        effective_delay = float(rate_plan.get("delay_sec_per_account") or 0.0)

    cache = MtprotoCache()
    known = cache.known_usernames() if resume else set()
    todo = [row["username"] for row in rows if row["username"] not in known]

    sessions = load_sessions_with_slots()
    if not sessions:
        raise RuntimeError("Session topilmadi — avval hc-auth-session qr")

    ctx = RunContext(
        probe_mode=False,
        flood_stop_sec=DEFAULT_FLOOD_STOP_SEC,
        delay_sec=effective_delay,
        stop_event=asyncio.Event(),
        slot_states={},
        per_slot_checks=Counter(),
        flood_events=[],
    )

    started = time.time()
    await _run_pool(todo=todo, sessions=sessions, ctx=ctx, cache=cache)

    elapsed = time.time() - started
    out_free = free_dest or FREE_PATH
    out_taken = taken_dest or TAKEN_PATH
    out_errors = errors_dest or ERRORS_PATH
    out_stats = stats_dest or FILTER_STATS_PATH
    export = _export_jsonl(
        rows,
        cache,
        free_dest=out_free,
        taken_dest=out_taken,
        errors_dest=out_errors,
    )
    cache.close()

    stats = {
        "mode": "filter",
        "source": str(source),
        "source_total": len(rows),
        "newly_checked": len(todo),
        "elapsed_sec": round(elapsed, 1),
        "workers": len(sessions),
        "delay_sec_per_account": effective_delay,
        "daily_limit_per_account": daily_limit_per_account
        or rate_plan.get("daily_limit_per_account"),
        "flood_events": ctx.flood_events,
        "per_slot_checks": dict(ctx.per_slot_checks),
        "rate_plan_source": str(RATE_PLAN_PATH) if RATE_PLAN_PATH.is_file() else None,
        **export,
        "free_dest": str(out_free),
        "taken_dest": str(out_taken),
        "errors_dest": str(out_errors),
        "cache_db": str(DEFAULT_DB_PATH),
    }
    out_stats.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats
