#!/usr/bin/env python3
"""Qolgan 6 username'ni @Brocontestuz da egallaydi — FloodWait'ni to'g'ri boshqarib.

Kanal yaratish cheklovi qattiq (2 tadan keyin kutish) → har MUVAFFAQIYATLI
yaratishdan keyin 60s pauza; FloodWait bo'lsa aynan o'sha nomzod qayta urinadi.
Bo'sh kanalni O'CHIRMAYDI (oldingi skriptdagi bug yo'q).
"""

from __future__ import annotations

import asyncio
import importlib
from typing import Any

from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.shared.infrastructure.config import get_settings

REMAINING = ["uzb453", "uzb480", "uzb592", "uzb863", "uzb972", "uz_105"]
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
GAP = 60  # muvaffaqiyatli yaratish orasidagi pauza (create-flood oldini)


async def flood_retry(coro_factory: Any, label: str, errors: Any) -> Any:
    """FloodWait bo'lsa kutib qayta urinadi. Boshqa xato → ko'tariladi."""
    while True:
        try:
            return await coro_factory()
        except errors.FloodWait as e:
            w = getattr(e, "value", 30)
            print(f"        ⏳ {label}: FloodWait {w}s — kutilmoqda")
            await asyncio.sleep(w + 3)


async def main() -> None:
    pyrogram = importlib.import_module("pyrogram")
    errors = importlib.import_module("pyrogram.errors")
    s = get_settings()
    sess = dict(load_sessions_with_slots())
    c = pyrogram.Client(
        name="hc5_resume",
        api_id=s.telegram_api_id,
        api_hash=s.telegram_api_hash,
        session_string=sess[5],
        in_memory=True,
        no_updates=True,
    )
    done, failed = [], []
    async with c:
        me = await c.get_me()
        print(f"Akkaunt: @{me.username}\n")
        for i, u in enumerate(REMAINING, 1):
            title = f"@{u} sotiladi"
            try:
                ch = await flood_retry(
                    lambda: c.create_channel(title, description=DESC),  # noqa: B023 - B023 closure is awaited within the same loop iteration
                    f"create @{u}",
                    errors,
                )
                await asyncio.sleep(2)
                await flood_retry(lambda: c.set_chat_username(ch.id, u), f"username @{u}", errors)  # noqa: B023 - B023 closure is awaited within the same loop iteration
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
                done.append((u, f"https://t.me/{u}"))
                print(f"  ✅ {i}/6  @{u}  https://t.me/{u}")
            except Exception as e:
                failed.append((u, type(e).__name__))
                print(f"  ❌ {i}/6  @{u}  → {type(e).__name__}: {str(e)[:55]}")
            if i < len(REMAINING):
                await asyncio.sleep(GAP)

    print("\n" + "═" * 55)
    print(f"✅ EGALLANDI ({len(done)}/6):")
    for u, link in done:
        print(f"   @{u:10} {link}")
    if failed:
        print(f"\n❌ QOLDI ({len(failed)}):")
        for u, err in failed:
            print(f"   @{u:10} {err}")


if __name__ == "__main__":
    asyncio.run(main())
