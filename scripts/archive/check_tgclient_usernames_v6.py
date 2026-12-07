#!/usr/bin/env python3
"""6-tur: 12 ta qo'shimcha nomzod — 'yashirish/panoh' semantik mavzusi davomi."""

from __future__ import annotations

import asyncio
import importlib
import time
from pathlib import Path

CANDIDATES = [
    "Cryptgram",  # crypt — yashirin dafn xonasi, "cryptography" bilan assotsiatsiya
    "Shroudgram",  # shroud — yashiruvchi parda
    "Wardgram",  # ward — himoya/qo'riqlash
    "Lairgram",  # lair — shaxsiy yashirin makon
    "Guisegram",  # guise — niqob/qiyofa
    "Murkgram",  # murk — qorong'ilik/xiralik
    "Gloamgram",  # gloam — alacakaranlik, kunning so'nishi
    "Stowgram",  # stow — yashirib qo'ymoq
    "Covegram",  # cove — xilvat qo'ltiq
    "Nestgram",  # nest — xavfsiz uy/in
    "Burrowgram",  # burrow — yer osti in
    "Maskgram",  # mask — niqob
]

assert len(CANDIDATES) == 12, f"12 ta kerak, {len(CANDIDATES)} ta bor"


async def _check_one(client, username: str) -> dict:
    errors = importlib.import_module("pyrogram.errors")
    t0 = time.perf_counter()
    try:
        ok = await client.check_username("me", username.lower())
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
        print("❌ Session topilmadi!")
        return

    slot_no, session_str = sessions[0]
    print(f"🔗 Slot {slot_no} sessiyasi ishlatilmoqda... (12 ta nomzod, 6-tur)")

    client = pyrogram.Client(
        name=f"hc_slot_{slot_no}",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=session_str,
        in_memory=True,
        no_updates=True,
    )

    available: list[str] = []
    taken: list[str] = []
    errors_list: list[tuple[str, str]] = []

    async with client:
        print(f"\n{'USERNAME':<28} {'HOLAT':<12} {'MS':>6}")
        print("─" * 50)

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
                errors_list.append((username, result["error"] or ""))

            err = f"  [{result['error']}]" if result["error"] else ""
            print(f"  {icon} @{username:<26} {result['ms']:>5.0f}ms{err}")

            if (i + 1) % 4 == 0:
                await asyncio.sleep(1.5)
            else:
                await asyncio.sleep(0.4)

    print("\n" + "═" * 50)
    print(f"\n🟢 BO'SH / mavjud ({len(available)} ta):")
    for u in available:
        print(f"   @{u}")

    print(f"\n🔴 BAND ({len(taken)} ta): {len(taken)}/{len(CANDIDATES)}")

    if errors_list:
        print(f"\n⚠️  MAXSUS ({len(errors_list)} ta):")
        for u, e in errors_list:
            print(f"   @{u} — {e}")

    out = Path(__file__).parent / "tgclient_username_results_v6.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write("Telegram client brendi — username tekshiruvi (6-tur)\n")
        f.write("=" * 50 + "\n\n")
        f.write("BO'SH (mavjud) USERNAME'LAR:\n")
        for u in available:
            f.write(f"@{u}\n")
        f.write("\nBAND USERNAME'LAR:\n")
        for u in taken:
            f.write(f"@{u}\n")
        if errors_list:
            f.write("\nMAXSUS:\n")
            for u, e in errors_list:
                f.write(f"@{u} — {e}\n")
        f.write(f"\nJami: {len(available)}/{len(CANDIDATES)} bo'sh\n")
    print(f"\n💾 Natija: {out}")


if __name__ == "__main__":
    asyncio.run(main())
