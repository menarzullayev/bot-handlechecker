#!/usr/bin/env python3
"""Har bir sessiyada foydalanuvchi OWNER (creator) bo'lgan kanal/guruhlarni sanaydi.

Telegram cheklovi: bir akkaunt ~10 ta PUBLIC (username'li) kanal/guruh ochishi
mumkin. Bepul username'larni kanal qilib egallash uchun eng "bo'sh" akkaunt kerak.
"""

from __future__ import annotations

import asyncio
import importlib

from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.shared.infrastructure.config import get_settings


async def audit(slot: int, sess: str, settings) -> dict:  # type: ignore[no-untyped-def]
    pyrogram = importlib.import_module("pyrogram")
    enums = importlib.import_module("pyrogram.enums")
    c = pyrogram.Client(
        name=f"hc_slot_{slot}",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=sess,
        in_memory=True,
        no_updates=True,
    )
    owned_ch = owned_grp = public_owned = total = 0
    me_name = ""
    async with c:
        me = await c.get_me()
        me_name = me.username or me.first_name or str(me.id)
        async for d in c.get_dialogs():
            chat = d.chat
            total += 1
            ctype = chat.type
            is_ch = ctype == enums.ChatType.CHANNEL
            is_grp = ctype in (enums.ChatType.SUPERGROUP, enums.ChatType.GROUP)
            if not (is_ch or is_grp):
                continue
            if getattr(chat, "is_creator", False):
                if is_ch:
                    owned_ch += 1
                else:
                    owned_grp += 1
                if getattr(chat, "username", None):
                    public_owned += 1
    return {
        "slot": slot,
        "user": me_name,
        "total_dialogs": total,
        "owned_channels": owned_ch,
        "owned_groups": owned_grp,
        "owned_total": owned_ch + owned_grp,
        "public_owned": public_owned,
    }


async def main() -> None:
    settings = get_settings()
    rows = []
    for slot, sess in load_sessions_with_slots():
        try:
            r = await audit(slot, sess, settings)
        except Exception as e:  # noqa: BLE001
            r = {"slot": slot, "user": "?", "error": type(e).__name__ + ": " + str(e)[:50]}
        rows.append(r)
        print(r)
        await asyncio.sleep(1)

    print("\n" + "═" * 70)
    print(
        f"{'SLOT':<5}{'AKKAUNT':<22}{'EGA:kanal':<11}{'EGA:guruh':<11}"
        f"{'PUBLIC ega':<11}{'BO_SH JOY (10-public)':<8}"
    )
    print("─" * 70)
    ok = [r for r in rows if "error" not in r]
    ok.sort(key=lambda r: r["public_owned"])
    for r in ok:
        headroom = 10 - r["public_owned"]
        print(
            f"{r['slot']:<5}@{r['user']:<21}{r['owned_channels']:<11}"
            f"{r['owned_groups']:<11}{r['public_owned']:<11}{headroom:<8}"
        )
    for r in rows:
        if "error" in r:
            print(f"{r['slot']:<5}XATO: {r['error']}")

    if ok:
        best = ok[0]
        print(
            f"\n🎯 ENG BO'SH: slot {best['slot']} (@{best['user']}) — "
            f"{best['public_owned']} public ega, {10 - best['public_owned']} joy bo'sh"
        )


if __name__ == "__main__":
    asyncio.run(main())
