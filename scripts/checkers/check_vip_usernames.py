#!/usr/bin/env python3
"""@vip10 .. @vip1000 username'larini MTProto orqali tekshiradi.

Telegram username qoidasi: kamida 5 belgi → @vip0..@vip9 (4 belgi) YAROQSIZ,
shuning uchun @vip10 dan boshlanadi (991 nomzod).

Uch holat ajratiladi:
  🟢 FREE     — check_username True (bepul olsa bo'ladi)
  🟣 FRAGMENT — UsernamePurchaseAvailable (Fragment auksionida PULLIK)
  🔴 TAKEN    — band (UsernameOccupied / False)
  ⚠️  ERROR    — boshqa

7 ta sessiya round-robin bilan aylanadi; FloodWait bo'lgan akkaunt "sovish"
vaqtigacha o'tkazib yuboriladi. Natija faylga yoziladi.
"""

from __future__ import annotations

import asyncio
import importlib
import os
import time

PREFIX = os.environ.get("VIP_PREFIX", "vip")  # "vip" yoki "vip_" ...
START = int(os.environ.get("VIP_START", "10"))
END = int(os.environ.get("VIP_END", "1000"))
CANDIDATES = [f"{PREFIX}{n}" for n in range(START, END + 1)]
_SAFE = PREFIX.rstrip("_") or "vip"  # fayl nomi uchun

# Faqat shu slotlarni ishlat (masalan "8,9,10"); bo'sh = hammasi.
# FloodWait'dagi eski akkauntlarni chetlab o'tish uchun.
_SLOTS_ENV = os.environ.get("VIP_SLOTS", "").strip()
ALLOW_SLOTS = {int(x) for x in _SLOTS_ENV.split(",") if x.strip()} if _SLOTS_ENV else None

# Har akkaunt uchun so'rovlar orasidagi minimal tanaffus (sekund).
# 2026-07-14 saboq: 1.2s + 1286/akkaunt → 22h FloodWait. Endi sekinroq (2.5s) +
# kamroq/akkaunt. Env VIP_DELAY bilan boshqarish mumkin.
PER_ACCT_DELAY = float(os.environ.get("VIP_DELAY", "2.5"))
# FloodWait bo'lganda akkaunt shu qadar sekund "sovийди"
COOLDOWN_PAD = 3


class Acct:
    def __init__(self, slot: int, client) -> None:  # type: ignore[no-untyped-def]
        self.slot = slot
        self.client = client
        self.ready_at = 0.0  # shu vaqtdan oldin ishlatilmaydi
        self.checks = 0


async def check_one(client, username: str):  # type: ignore[no-untyped-def]
    """(holat, xato_matni). holat: FREE|FRAGMENT|TAKEN|INVALID|ERROR|FLOOD."""
    errors = importlib.import_module("pyrogram.errors")
    try:
        ok = await client.check_username("me", username)
        return ("FREE" if ok else "TAKEN"), None
    except errors.FloodWait as e:
        return "FLOOD", getattr(e, "value", 30)
    except errors.UsernamePurchaseAvailable:
        return "FRAGMENT", None
    except errors.UsernameInvalid:
        return "INVALID", None
    except errors.UsernameOccupied:
        return "TAKEN", None
    except Exception as exc:  # noqa: BLE001
        name = type(exc).__name__
        # "not occupied" turidagi xatolar aslida bo'sh degani
        if "NotOccupied" in name:
            return "FREE", None
        return "ERROR", f"{name}: {str(exc)[:50]}"


async def main() -> None:
    from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
    from handlechecker.shared.infrastructure.config import get_settings

    pyrogram = importlib.import_module("pyrogram")
    settings = get_settings()
    sessions = load_sessions_with_slots()
    if ALLOW_SLOTS is not None:
        sessions = [(s, sess) for s, sess in sessions if s in ALLOW_SLOTS]
    if not sessions:
        print("❌ Sessiya topilmadi.")
        return

    print(
        f"🔗 {len(sessions)} sessiya {[s for s, _ in sessions]} | "
        f"{len(CANDIDATES)} nomzod (@{PREFIX}{START} .. @{PREFIX}{END}) | "
        f"delay {PER_ACCT_DELAY}s\n"
    )

    accts: list[Acct] = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_slot_{slot_no}",
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
            session_string=sess,
            in_memory=True,
            no_updates=True,
        )
        await c.start()
        accts.append(Acct(slot_no, c))

    free, fragment, taken, reserved, other = [], [], [], [], []
    ai = 0  # round-robin indeks
    i = 0
    try:
        while i < len(CANDIDATES):
            username = CANDIDATES[i]
            now = time.monotonic()
            # Ishlashga tayyor akkauntni topamiz (ready_at o'tgan)
            acct = None
            for _ in range(len(accts)):
                cand = accts[ai % len(accts)]
                ai += 1
                if cand.ready_at <= now:
                    acct = cand
                    break
            if acct is None:
                # Hammasi soviyapti — eng erta bo'shaydiganini kutamiz
                wait = min(a.ready_at for a in accts) - now
                await asyncio.sleep(max(wait, 0.5))
                continue

            state, extra = await check_one(acct.client, username)
            acct.checks += 1

            if state == "FLOOD":
                acct.ready_at = time.monotonic() + extra + COOLDOWN_PAD
                print(f"  ⏳ slot {acct.slot}: FloodWait {extra}s → soviyapti")
                continue  # o'sha username qayta urinadi (i o'zgarmaydi)

            acct.ready_at = time.monotonic() + PER_ACCT_DELAY
            i += 1

            if state == "FREE":
                free.append(username)
                print(f"  🟢 @{username}  BEPUL!")
            elif state == "FRAGMENT":
                fragment.append(username)
                print(f"  🟣 @{username}  Fragment (pullik)")
            elif state == "TAKEN":
                taken.append(username)
            elif state == "INVALID":
                reserved.append(username)  # collectible/rezerv — jim sanaymiz
            else:
                other.append((username, extra))
                print(f"  ⚠️  @{username}  {extra}")

            if i % 100 == 0:
                print(
                    f"     … {i}/{len(CANDIDATES)}  "
                    f"(🟢{len(free)} 🟣{len(fragment)} 🔴band {len(taken)} "
                    f"⛔rezerv {len(reserved)})"
                )
    finally:
        for a in accts:
            await a.client.stop()

    print("\n" + "═" * 46)
    print(f"🟢 BEPUL ({len(free)}): " + (", ".join("@" + u for u in free) or "yo'q"))
    print(
        f"🟣 FRAGMENT/pullik ({len(fragment)}): "
        + (", ".join("@" + u for u in fragment[:30]) + (" …" if len(fragment) > 30 else ""))
    )
    print(f"🔴 BAND (kimdadir): {len(taken)}")
    print(f"⛔ REZERV/collectible (olib bo'lmaydi): {len(reserved)}")
    if other:
        print(f"⚠️  XATO ({len(other)})")
    print("Akkaunt yuklamasi:", {a.slot: a.checks for a in accts})

    from handlechecker.shared.infrastructure.config import PROJECT_ROOT

    suffix = "_underscore" if PREFIX.endswith("_") else ""
    results_dir = PROJECT_ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    out = results_dir / f"{_SAFE}{suffix}_{START}-{END}_results.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write(f"BEPUL ({len(free)}):\n")
        f.writelines(f"@{u}\n" for u in free)
        f.write(f"\nFRAGMENT/pullik ({len(fragment)}):\n")
        f.writelines(f"@{u}\n" for u in fragment)
        f.write(f"\nBAND/kimdadir ({len(taken)}):\n")
        f.writelines(f"@{u}\n" for u in taken)
        f.write(f"\nREZERV/collectible: {len(reserved)} ta\n")
        if other:
            f.write("\nXATO:\n")
            f.writelines(f"@{u}  {e}\n" for u, e in other)
    print(f"\n💾 {out}")


if __name__ == "__main__":
    asyncio.run(main())
