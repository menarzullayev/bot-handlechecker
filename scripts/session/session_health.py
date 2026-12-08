#!/usr/bin/env python3
"""Har sessiyaga BITTA check_username probe — kim FloodWait'da, kim sog'lom."""

from __future__ import annotations

import asyncio
import importlib

from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.shared.infrastructure.config import get_settings


async def probe(slot: int, sess: str, settings) -> tuple[int, str]:  # type: ignore[no-untyped-def]
    pyrogram = importlib.import_module("pyrogram")
    errors = importlib.import_module("pyrogram.errors")
    c = pyrogram.Client(
        name=f"h{slot}",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=sess,
        in_memory=True,
        no_updates=True,
    )
    try:
        async with c:
            me = await c.get_me()
            try:
                await c.check_username("me", "zzqwtestprobe99")
                return slot, f"🟢 SOG'LOM  @{me.username or me.first_name}"
            except errors.FloodWait as e:
                w = getattr(e, "value", 0)
                return (
                    slot,
                    f"⏳ FLOODWAIT {w}s ({w / 3600:.1f} soat)  @{me.username or me.first_name}",
                )
            except Exception as e:  # noqa: BLE001
                return (
                    slot,
                    f"🟢 SOG'LOM (probe: {type(e).__name__})  @{me.username or me.first_name}",
                )
    except Exception as e:  # noqa: BLE001
        return slot, f"❌ ULANMADI: {type(e).__name__}: {str(e)[:40]}"


async def main() -> None:
    settings = get_settings()
    sessions = load_sessions_with_slots()
    print(f"{len(sessions)} sessiya tekshirilmoqda...\n")
    healthy = []
    for slot, sess in sessions:
        s, msg = await probe(slot, sess, settings)
        print(f"  slot {s:2}: {msg}", flush=True)
        if msg.startswith("🟢"):
            healthy.append(s)
        await asyncio.sleep(1.5)
    print(f"\n🟢 SOG'LOM slotlar ({len(healthy)}): {healthy}")


if __name__ == "__main__":
    asyncio.run(main())
