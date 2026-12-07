#!/usr/bin/env python3
"""Qisqa story bot nomlariga /start: ketma-ket yuborish, kutish, javoblarni yig'ish."""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, TypeVar

from handlechecker.config import get_settings
from handlechecker.telegram.session_store import load_sessions_with_slots
from handlechecker.words.fetch import DEFAULT_DATA_DIR

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from probe_story_bots_start import _classify, _msg_to_dict, _write_analysis

OUT_DIR = DEFAULT_DATA_DIR / "processed"
SCAN_PATH = OUT_DIR / "story_bot_short_scan.json"
REPORT_JSON = OUT_DIR / "story_bot_short_probe_report.json"
REPORT_MD = OUT_DIR / "story_bot_short_probe_analysis.md"

T = TypeVar("T")
_FLOOD_RE = re.compile(r"(\d+)\s*second", re.I)


def _load_taken_bots(path: Path) -> list[str]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    out: list[str] = []
    for row in rows:
        if row.get("fragment") == "unlisted" and row.get("tme") == "maybe_free":
            continue
        u = (row.get("username") or "").lstrip("@").lower()
        if u:
            out.append(u)
    return sorted(set(out))


def _flood_wait_sec(exc: BaseException) -> int | None:
    for attr in ("value", "x", "seconds"):
        v = getattr(exc, attr, None)
        if v is not None:
            try:
                return max(int(v), 0)
            except TypeError, ValueError:
                pass
    m = _FLOOD_RE.search(str(exc))
    if m:
        return int(m.group(1))
    return None


def _exc_code(exc: BaseException) -> str:
    return str(getattr(exc, "ID", type(exc).__name__))


async def _with_flood_retry(
    label: str,
    fn: Callable[[], Awaitable[T]],
    *,
    max_retries: int = 8,
    max_wait_sec: int = 120,
) -> T:
    last: BaseException | None = None
    for attempt in range(max_retries + 1):
        try:
            return await fn()
        except Exception as exc:
            last = exc
            wait = _flood_wait_sec(exc)
            code = _exc_code(exc)
            if wait is None or code != "FLOOD_WAIT_X":
                raise
            if wait > max_wait_sec:
                raise RuntimeError(f"{label}: FloodWait {wait}s (> {max_wait_sec}s limit)") from exc
            print(f"  {label}: FloodWait {wait}s, retry {attempt + 1}/{max_retries}", flush=True)
            await asyncio.sleep(wait + 1)
    assert last is not None
    raise last


async def _first_working_slot(
    sessions: list[tuple[int, str]],
    *,
    api_id: int,
    api_hash: str,
    prefer: int | None = None,
) -> tuple[int, str]:
    order: list[tuple[int, str]] = []
    if prefer is not None:
        order.extend((s, v) for s, v in sessions if s == prefer)
    order.extend((s, v) for s, v in sessions if prefer is None or s != prefer)

    from pyrogram import Client

    last_err: BaseException | None = None
    for slot, session_string in order:
        app = Client(
            name=f"hc_slot_probe_{slot}",
            api_id=api_id,
            api_hash=api_hash,
            session_string=session_string,
            in_memory=True,
        )
        try:
            await app.start()
            me = await app.get_me()
            await app.stop()
            print(f"slot={slot} ({me.first_name}) tanlandi", flush=True)
            return slot, session_string
        except Exception as exc:
            last_err = exc
            print(f"slot={slot} ishlamaydi: {_exc_code(exc)}", flush=True)
            try:
                await app.stop()
            except Exception:
                pass
    raise RuntimeError("Hech qaysi userbot sessiyasi ishlamayapti") from last_err


async def probe_bulk(
    bots: list[str],
    *,
    slot: int | None = 1,
    send_delay_sec: float = 2.5,
    wait_sec: float = 10.0,
    check_delay_sec: float = 1.5,
) -> list[dict[str, Any]]:
    from pyrogram import Client

    sessions = load_sessions_with_slots()
    if not sessions:
        raise RuntimeError("Userbot sessiyasi topilmadi")

    settings = get_settings()
    if not settings.telegram_configured:
        raise RuntimeError("TELEGRAM_API_ID / TELEGRAM_API_HASH kerak")

    slot, session_string = await _first_working_slot(
        sessions,
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        prefer=slot,
    )

    app = Client(
        name="hc_story_short_bulk",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=session_string,
        in_memory=True,
    )

    send_results: dict[str, dict[str, Any]] = {}
    t_start = time.perf_counter()

    await app.start()
    try:
        print(
            f"slot={slot} ketma-ket /start -> {len(bots)} bot "
            f"(send_delay={send_delay_sec}s, wait={wait_sec}s)",
            flush=True,
        )

        for i, bot in enumerate(bots):
            row: dict[str, Any] = {"username": bot, "index": i + 1}
            try:
                await _with_flood_retry(
                    f"send @{bot}",
                    lambda b=bot: app.send_message(b, "/start"),
                )
                row["send_status"] = "ok"
            except Exception as exc:
                row["send_status"] = "error"
                row["send_error"] = str(exc)[:500]
                row["send_error_code"] = _exc_code(exc)
            send_results[bot] = row
            print(
                f"[send {i + 1}/{len(bots)}] @{bot} -> {row['send_status']}"
                + (f" ({row.get('send_error_code')})" if row.get("send_error_code") else ""),
                flush=True,
            )
            if send_delay_sec > 0 and i + 1 < len(bots):
                await asyncio.sleep(send_delay_sec)

        send_ok = sum(1 for r in send_results.values() if r.get("send_status") == "ok")
        print(
            f"Yuborildi: {send_ok}/{len(bots)} ({time.perf_counter() - t_start:.1f}s)", flush=True
        )

        await asyncio.sleep(wait_sec)
        print(f"{wait_sec}s kutildi, javoblar tekshirilmoqda...", flush=True)

        results: list[dict[str, Any]] = []
        for i, bot in enumerate(bots):
            row = dict(send_results.get(bot, {"username": bot}))
            if row.get("send_status") != "ok":
                row["status"] = "send_failed"
                results.append(row)
                print(f"[check {i + 1}/{len(bots)}] @{bot} -> send_failed", flush=True)
                continue

            t0 = time.perf_counter()
            try:
                msgs: list[Any] = []

                async def _read_history(b: str = bot) -> None:
                    nonlocal msgs
                    async for m in app.get_chat_history(b, limit=8):
                        if m.from_user and m.from_user.is_bot:
                            msgs.append(m)

                await _with_flood_retry(f"history @{bot}", _read_history)
                if not msgs:
                    row["status"] = "no_reply"
                else:
                    parsed = [_msg_to_dict(m) for m in reversed(msgs[:3])]
                    row["status"] = "ok"
                    row["messages"] = parsed
                    main = parsed[-1]
                    row["analysis"] = _classify(main.get("text", ""), main.get("buttons") or [])
                    row["reply_count"] = len(msgs)
            except Exception as exc:
                row["status"] = "error"
                row["error"] = str(exc)[:500]
                row["error_code"] = _exc_code(exc)
            row["check_elapsed_sec"] = round(time.perf_counter() - t0, 2)
            results.append(row)
            print(
                f"[check {i + 1}/{len(bots)}] @{bot} -> {row.get('status')}"
                + (f" ({row.get('error_code')})" if row.get("error_code") else ""),
                flush=True,
            )
            if check_delay_sec > 0 and i + 1 < len(bots):
                await asyncio.sleep(check_delay_sec)

        return results
    finally:
        await app.stop()


def main() -> None:
    p = argparse.ArgumentParser(description="Qisqa story botlar bulk /start probe")
    p.add_argument("--slot", type=int, default=1, help="Afzal slot (ishlamasa keyingisi)")
    p.add_argument("--send-delay", type=float, default=2.5, help="Har /start oralig'i (s)")
    p.add_argument("--wait", type=float, default=10.0, help="Barcha yuborilgach kutish (s)")
    p.add_argument("--check-delay", type=float, default=1.5, help="History oralig'i (s)")
    args = p.parse_args()

    bots = _load_taken_bots(SCAN_PATH)
    if not bots:
        raise SystemExit(f"Band bot topilmadi: {SCAN_PATH}")

    results = asyncio.run(
        probe_bulk(
            bots,
            slot=args.slot,
            send_delay_sec=args.send_delay,
            wait_sec=args.wait,
            check_delay_sec=args.check_delay,
        )
    )
    REPORT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_analysis(results)
    ok = sum(1 for r in results if r.get("status") == "ok")
    send_ok = sum(1 for r in results if r.get("send_status") == "ok")
    print(f"\nYozildi: {REPORT_JSON}\n         {REPORT_MD}")
    print(f"send_ok={send_ok}/{len(results)} reply_ok={ok}/{len(results)}")


if __name__ == "__main__":
    main()
