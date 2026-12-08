#!/usr/bin/env python3
"""Bepul username'larni @Brocontestuz (slot 5) da kanal qilib egallaydi.

Har biri uchun: kanal yarat → username biriktir → tavsif → "sotiladi" posti.
Username biriktirish muvaffaqiyatsiz bo'lsa (masalan PUBLIC_TOO_MUCH) — bo'sh
kanal o'chiriladi va nomzod "muvaffaqiyatsiz" deb belgilanadi (slot 6 uchun).
"""

from __future__ import annotations

import asyncio
import importlib

from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.shared.infrastructure.config import get_settings

USERNAMES = ["uzb379", "uzb410", "uzb453", "uzb480", "uzb592", "uzb863", "uzb972", "uz_105"]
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


async def main() -> None:
    pyrogram = importlib.import_module("pyrogram")
    s = get_settings()
    sessions = dict(load_sessions_with_slots())
    c = pyrogram.Client(
        name="hc5_claim",
        api_id=s.telegram_api_id,
        api_hash=s.telegram_api_hash,
        session_string=sessions[5],
        in_memory=True,
        no_updates=True,
    )
    done, failed = [], []
    async with c:
        me = await c.get_me()
        print(f"Akkaunt: @{me.username} (id {me.id})\n")
        for i, u in enumerate(USERNAMES, 1):
            title = f"@{u} sotiladi"
            try:
                ch = await c.create_channel(title, description=DESC)
                await asyncio.sleep(2)
                await c.set_chat_username(ch.id, u)
                await asyncio.sleep(1.5)
                msg = await c.send_message(ch.id, POST.format(u=u))
                # Postni pin qilamiz — kanal ochilganda birinchi ko'rinadi
                try:  # noqa: SIM105 - SIM105 best-effort step: the error is ignored on purpose
                    await c.pin_chat_message(ch.id, msg.id, disable_notification=True)
                except Exception:  # noqa: S110 - S110 best-effort step: the error is ignored on purpose
                    pass
                link = f"https://t.me/{u}"
                done.append((u, ch.id, link))
                print(f"  ✅ {i}/8  @{u}  → kanal {ch.id}  {link}")
            except Exception as e:
                name = type(e).__name__
                failed.append((u, name))
                print(f"  ❌ {i}/8  @{u}  → {name}: {str(e)[:60]}")
                # username biriktirilmagan bo'lsa, bo'sh kanalni tozalaymiz
                try:
                    if "ch" in dir() and ch and not any(d[0] == u for d in done):
                        await c.delete_channel(ch.id)
                        print("        (bo'sh kanal o'chirildi)")
                except Exception:  # noqa: S110 - S110 best-effort step: the error is ignored on purpose
                    pass
            await asyncio.sleep(4)  # kanallar orasida — flood oldini

    print("\n" + "═" * 55)
    print(f"✅ EGALLANDI ({len(done)}/8):")
    for u, cid, link in done:  # noqa: B007 - B007 loop index unused on purpose
        print(f"   @{u:10} {link}")
    if failed:
        print(f"\n❌ MUVAFFAQIYATSIZ ({len(failed)}) — slot 6 ga o'tkazish kerak:")
        for u, err in failed:
            print(f"   @{u:10} {err}")


if __name__ == "__main__":
    asyncio.run(main())
