#!/usr/bin/env python3
"""GuardBot NEWS kanali uchun 30 ta username variantini MTProto orqali tekshiradi.

Kanal username'lari 'bot' bilan TUGAMASLIGI kerak (trailing 'bot' bot'larga rezerv).
"""

from __future__ import annotations

import asyncio
import importlib
import time
from pathlib import Path

# 30 ta news-kanal nomzodi (Rose'ning MarieNews'idan farqli, GuardBot brendi).
CANDIDATES = [
    # ── GuardBot + news/updates ──────────────────────────────────
    "GuardBotNews",
    "GuardBotUpdates",
    "GuardBotHQ",
    "GuardBotLog",
    "GuardBotFeed",
    "GuardBotBlog",
    "GuardBotChannel",
    "GuardBotOfficial",
    "GuardBotAnnounce",
    "GuardBotStatus",
    "GuardBotAlerts",
    "GuardBotDaily",
    "GuardBotInside",
    "GuardBotDev",
    "GuardBotLabs",
    "GuardBotWire",
    "GuardBotPress",
    "GuardBotZone",
    "GuardBotHub",
    "GuardBotCore",
    # ── Shield / Guardian variantlar ─────────────────────────────
    "GuardShieldNews",
    "ShieldGuardNews",
    "GuardianHQNews",
    "TheGuardBotNews",
    # ── BugVector domen bog'liqligi ──────────────────────────────
    "GuardBotVector",
    "BugVectorNews",
    "BugVectorGuard",
    # ── regional / boshqa ────────────────────────────────────────
    "GuardBotUz",
    "GuardBotSecure",
    "GuardBotWatch",
]

assert len(CANDIDATES) == 30, f"30 ta kerak, {len(CANDIDATES)} ta bor"


async def _check_one(client, username: str) -> dict:
    errors = importlib.import_module("pyrogram.errors")
    t0 = time.perf_counter()
    try:
        ok = await client.check_username("me", username)
        ms = (time.perf_counter() - t0) * 1000
        return {"username": username, "available": ok, "ms": round(ms, 1), "error": None}
    except errors.FloodWait:
        raise
    except Exception as exc:
        ms = (time.perf_counter() - t0) * 1000
        return {"username": username, "available": None, "ms": round(ms, 1), "error": str(exc)[:60]}


async def main() -> None:
    from handlechecker.config import get_settings
    from handlechecker.telegram.session_store import load_sessions_with_slots

    pyrogram = importlib.import_module("pyrogram")
    settings = get_settings()

    sessions = load_sessions_with_slots()
    if not sessions:
        print("❌ Session topilmadi! handlechecker/.env da HC_SESSION_* sozlang.")
        return

    slot_no, session_str = sessions[0]
    print(f"🔗 Slot {slot_no} sessiyasi ishlatilmoqda...")

    client = pyrogram.Client(
        name=f"hc_slot_{slot_no}",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=session_str,
        in_memory=True,
        no_updates=True,
    )

    available, taken, errors_list = [], [], []

    async with client:
        print(f"\n{'USERNAME':<28} {'HOLAT':<10} {'MS':>6}")
        print("─" * 52)
        for i, username in enumerate(CANDIDATES):
            try:
                result = await _check_one(client, username)
            except Exception as e:
                if "FloodWait" in type(e).__name__:
                    wait = getattr(e, "value", 30)
                    print(f"  ⏳ FloodWait {wait}s — kutilmoqda...")
                    await asyncio.sleep(wait + 1)
                    result = await _check_one(client, username)
                else:
                    result = {
                        "username": username,
                        "available": None,
                        "ms": 0,
                        "error": str(e)[:60],
                    }

            if result["available"] is True:
                icon = "✅"
                available.append(username)
            elif result["available"] is False:
                icon = "❌"
                taken.append(username)
            else:
                icon = "⚠️ "
                errors_list.append((username, result["error"]))

            err = f"  [{result['error']}]" if result["error"] else ""
            print(f"  {icon} @{username:<26} {result['ms']:>5.0f}ms{err}")

            if (i + 1) % 4 == 0:
                await asyncio.sleep(1.5)
            else:
                await asyncio.sleep(0.4)

    print("\n" + "═" * 52)
    print(f"\n🟢 BO'SH ({len(available)} ta):")
    for u in available:
        print(f"   @{u}")
    print(f"\n🔴 BAND: {len(taken)}/{len(CANDIDATES)}")
    if errors_list:
        print(f"\n⚠️  XATO ({len(errors_list)} ta): {[u for u, _ in errors_list]}")

    out = Path(__file__).parent / "news_username_results.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write("BO'SH NEWS-KANAL USERNAME'LAR:\n")
        for u in available:
            f.write(f"@{u}\n")
        f.write(f"\nJami: {len(available)}/{len(CANDIDATES)} bo'sh\n")
    print(f"\n💾 Natija: {out}")


if __name__ == "__main__":
    asyncio.run(main())
