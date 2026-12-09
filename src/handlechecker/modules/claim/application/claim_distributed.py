#!/usr/bin/env python3
"""15 bepul vip username'ni akkauntlarga BO'LIB egallaydi (har biriga 2-3 ta).

Akkauntlar KETMA-KET ishlanadi (bir vaqtda bitta mijoz — session konflikti yo'q).
Har biri uchun: check_username → create_channel → set_username → post → pin.
FloodWait bo'lsa kutib qayta urinadi. Bir akkaunt kam kanal ochgani uchun
create-flood minimal.
"""

from __future__ import annotations

import asyncio
import importlib

from handlechecker.modules.claim.application.flood import AccountFloodedError, flood_retry
from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.shared.infrastructure.config import get_settings

# slot → [username'lar]
ASSIGN = {
    6: ["vip1765", "vip1769", "vip2830"],
    3: ["vip2918", "vip2946", "vip3129"],
    4: ["vip3142", "vip3428", "vip3723"],
    1: ["vip3982", "vip4278"],
    7: ["vip4283", "vip4611"],
    2: ["vip4613", "vip5194"],
}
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
GAP = 20  # bitta akkauntdagi kanallar orasidagi pauza


async def main() -> None:
    pyrogram = importlib.import_module("pyrogram")
    errors = importlib.import_module("pyrogram.errors")
    s = get_settings()
    sess = dict(load_sessions_with_slots())

    done: list[tuple[int, str | None, str]] = []
    failed: list[tuple[int, str, str]] = []
    taken: list[str] = []
    for slot, unames in ASSIGN.items():
        c = pyrogram.Client(
            name=f"hc{slot}_dist",
            api_id=s.telegram_api_id,
            api_hash=s.telegram_api_hash,
            session_string=sess[slot],
            in_memory=True,
            no_updates=True,
        )
        async with c:
            me = await c.get_me()
            print(f"\n━━ slot {slot} @{me.username} ━━", flush=True)
            for j, u in enumerate(unames):
                try:
                    free = await flood_retry(
                        lambda: c.check_username("me", u),  # noqa: B023 - B023 closure is awaited within the same loop iteration
                        f"check @{u}",
                        errors,
                    )
                    if not free:
                        taken.append(u)
                        print(f"  🔴 @{u} endi band — o'tkazildi", flush=True)
                        continue
                    ch = await flood_retry(
                        lambda: c.create_channel(f"@{u} sotiladi", description=DESC),  # noqa: B023 - B023 closure is awaited within the same loop iteration
                        f"create @{u}",
                        errors,
                    )
                    await asyncio.sleep(2)
                    await flood_retry(
                        lambda: c.set_chat_username(ch.id, u),  # noqa: B023 - B023 closure is awaited within the same loop iteration
                        f"username @{u}",
                        errors,
                    )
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
                    print(f"  ✅ @{u}  https://t.me/{u}", flush=True)
                except AccountFloodedError as e:
                    failed.extend((slot, v, "AccountFloodedError") for v in unames[j:])
                    print(
                        f"  ⛔ slot {slot}: {e}; qolgan username'lar o'tkazib yuboriladi",
                        flush=True,
                    )
                    break
                except Exception as e:
                    failed.append((slot, u, type(e).__name__))
                    print(f"  ❌ @{u}  {type(e).__name__}: {str(e)[:50]}", flush=True)
                if j < len(unames) - 1:
                    await asyncio.sleep(GAP)
        await asyncio.sleep(3)

    print("\n" + "═" * 55, flush=True)
    print(f"✅ EGALLANDI ({len(done)}):", flush=True)
    for slot, un, u in done:
        print(f"   @{u:9} → @{un} (slot {slot})  https://t.me/{u}", flush=True)
    if taken:
        print(f"\n🔴 endi band bo'lib qolgan ({len(taken)}): {taken}", flush=True)
    if failed:
        print(f"\n❌ xato ({len(failed)}):", flush=True)
        for slot, u, err in failed:
            print(f"   @{u} (slot {slot}) {err}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
