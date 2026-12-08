#!/usr/bin/env python3
"""5 bepul vip username'ni 5 XAR XIL akkauntga bittadan egallaydi (eng past xavf).

Bir akkaunt faqat 1 kanal ochadi → "2 tadan keyin cheklov" umuman bo'lmaydi.
Akkauntlar ketma-ket, oralig'iga pauza. Har biri: check → create → username → post → pin.
"""

from __future__ import annotations

import asyncio
import importlib
from typing import Any

from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.shared.infrastructure.config import get_settings

# slot → username (har akkauntga bitta, sog'lom slotlar 13-17)
ASSIGN = [
    (13, "vip5853"),
    (14, "vip6139"),
    (15, "vip8648"),
    (16, "vip8963"),
    (17, "vip9858"),
]
CONTACT = "menarzullayev"
DESC = "Qisqa, yodda qoladigan Telegram username sotiladi. Aloqa: @" + CONTACT
POST = (
    "🔥 @{u} — SOTILADI\n\n"
    "Qisqa, yodda qoladigan va brendga mos Telegram username.\n\n"
    "✅ Narxlar kelishuv asosida\n"
    "✅ To'lovdan so'ng username beriladi\n"
    "✅ Kanal, guruh yoki shaxsiy akkaunt uchun ideal\n\n"
    "💬 Narx va kelishuv uchun yozing: @" + CONTACT
)
GAP = 8  # akkauntlar orasidagi pauza


async def flood_retry(factory: Any, label: str, errors: Any) -> Any:
    while True:
        try:
            return await factory()
        except errors.FloodWait as e:
            w = getattr(e, "value", 30)
            print(f"      ⏳ {label}: FloodWait {w}s", flush=True)
            await asyncio.sleep(w + 3)


async def main() -> None:
    pyrogram = importlib.import_module("pyrogram")
    errors = importlib.import_module("pyrogram.errors")
    s = get_settings()
    sess = dict(load_sessions_with_slots())

    done, failed, taken = [], [], []
    for slot, u in ASSIGN:
        c = pyrogram.Client(
            name=f"hc{slot}_c5",
            api_id=s.telegram_api_id,
            api_hash=s.telegram_api_hash,
            session_string=sess[slot],
            in_memory=True,
            no_updates=True,
        )
        async with c:
            me = await c.get_me()
            try:
                free = await flood_retry(lambda: c.check_username("me", u), f"check @{u}", errors)  # noqa: B023 - B023 closure is awaited within the same loop iteration
                if not free:
                    taken.append(u)
                    print(f"  🔴 slot {slot} @{me.username}: @{u} endi band", flush=True)
                else:
                    ch = await flood_retry(
                        lambda: c.create_channel(f"@{u} sotiladi", description=DESC),  # noqa: B023 - B023 closure is awaited within the same loop iteration
                        f"create @{u}",
                        errors,
                    )
                    await asyncio.sleep(2)
                    await flood_retry(lambda: c.set_chat_username(ch.id, u), f"un @{u}", errors)  # noqa: B023 - B023 closure is awaited within the same loop iteration
                    await asyncio.sleep(1.5)
                    msg = await flood_retry(
                        lambda: c.send_message(ch.id, POST.format(u=u)),  # noqa: B023 - B023 closure is awaited within the same loop iteration
                        f"post @{u}",
                        errors,
                    )
                    try:  # noqa: SIM105 - SIM105 best-effort step: the error is ignored on purpose
                        await c.pin_chat_message(ch.id, msg.id, disable_notification=True)
                    except Exception:  # noqa: S110 - S110 best-effort step: the error is ignored on purpose
                        pass
                    done.append((slot, me.username, u))
                    print(f"  ✅ slot {slot} @{me.username}: @{u}  https://t.me/{u}", flush=True)
            except Exception as e:
                failed.append((slot, u, type(e).__name__))
                print(f"  ❌ slot {slot}: @{u}  {type(e).__name__}: {str(e)[:45]}", flush=True)
        await asyncio.sleep(GAP)

    print("\n" + "═" * 50, flush=True)
    print(f"✅ EGALLANDI ({len(done)}):", flush=True)
    for slot, un, u in done:
        print(f"   @{u:9} → @{un} (slot {slot})  https://t.me/{u}", flush=True)
    if taken:
        print(f"\n🔴 endi band ({len(taken)}): {taken}", flush=True)
    if failed:
        print(f"\n❌ xato ({len(failed)}): {failed}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
