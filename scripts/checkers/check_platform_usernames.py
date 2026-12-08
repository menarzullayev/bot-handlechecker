#!/usr/bin/env python3
"""Sport dasturlash platformasi brend nomlari: MTProto check_username.

Telegram public username namespace bir — kanal/guruh/user uchun bir xil.
"""

from __future__ import annotations

import asyncio
import importlib
import re
import time

# Asosiy brendlar (lotin, Telegram qoidalariga mos)
CORE = [
    "mantiq",
    "mantiqa",
    "bosqich",
    "qadam",
    "vazifa",
    "uchqun",
    "nuqta",
    "asos",
    "kelajak",
    "meros",
    "tafakkur",
    "yechora",
    "kodmeros",
    "ilmora",
    "masalax",
    "solvra",
    "algora",
    "pathiq",
    "rankor",
    "codara",
    "olympiq",
    "judica",
    "yechlab",
    "kodbosqich",
    "devmentor",
    "algoyol",
    "solveuz",
    "stackora",
    "yechio",
    "kodly",
    "solvio",
    "rankly",
    "algoy",
    "devora",
    "kodora",
    "yechix",
    "mantio",
    "bosqly",
    "qadra",
    "vazly",
    "uchly",
    "nuqly",
    "yechify",
    "kodify",
    "mantify",
    "bosqify",
    "ilmify",
    "yechbase",
    "kodbase",
    "algobase",
    "yechflow",
    "kodflow",
    "solpath",
    "rankpath",
    "zentiq",
    "talvix",
    "meriqo",
    "fikora",
    "oyniq",
    "zarbix",
    "kelora",
    "navly",
    "xorly",
    "tafly",
    "vazora",
    "masly",
    "rankora",
    "judly",
    "stackly",
    "codiq",
    "solviq",
    "alviq",
    "yecharena",
    "kodarena",
    "mantiq_lab",
    "bosqichdev",
    "olimpkod",
    "devqadam",
    "rankuz",
    "kodustoz",
    "yechustoz",
    "yechi",
    "algor",
    "solvi",
    "ranko",
    "devly",
    "bosqo",
    "qadmo",
    "vazfo",
]

SUFFIXES = ["", "_uz", "_app", "_official", "_hub", "_club", "_pro", "_plus"]

CHANNEL_GROUP: list[str] = []
for base in CORE:
    for suf in SUFFIXES:
        u = f"{base}{suf}" if suf else base
        if 5 <= len(u) <= 32 and re.fullmatch(r"[a-z][a-z0-9_]{4,31}", u):
            CHANNEL_GROUP.append(u)

BOT_CORE = [
    "mantiq",
    "bosqich",
    "yechora",
    "solvra",
    "algora",
    "solvio",
    "mantio",
    "kelora",
    "devora",
    "yechlab",
    "solveuz",
    "stackora",
    "fikora",
    "yechio",
    "kodora",
    "rankor",
    "codara",
    "olympiq",
    "yechix",
    "solviq",
]

BOTS: list[str] = []
for base in BOT_CORE:
    for u in (f"{base}bot", f"{base}_bot", f"{base}_uz_bot"):
        if 5 <= len(u) <= 32 and re.fullmatch(r"[a-z][a-z0-9_]{4,31}", u):
            BOTS.append(u)

CANDIDATES = list(dict.fromkeys(CHANNEL_GROUP + BOTS))

PER_ACCT_DELAY = float(__import__("os").environ.get("VIP_DELAY", "2.5"))
COOLDOWN_PAD = 3
_SLOTS_ENV = __import__("os").environ.get("VIP_SLOTS", "").strip()
ALLOW_SLOTS = {int(x) for x in _SLOTS_ENV.split(",") if x.strip()} if _SLOTS_ENV else None


def brand_score(u: str) -> tuple[int, str]:
    score = 0
    kind = "bot" if u.endswith("bot") else "channel_group"
    cores = tuple(CORE)
    bare = u.replace("_uz", "").replace("_app", "").replace("_bot", "").replace("bot", "")
    if bare in cores:
        score += 100
    if any(bare.startswith(c) or c.startswith(bare) for c in cores if len(c) >= 5):
        score += 40
    if u.endswith("_uz") or u.endswith("uz"):
        score += 8
    if u.endswith("bot"):
        score += 30
    if re.search(r"\d", u):
        score -= 10
    if u.count("_") >= 2:
        score -= 6
    if len(u) > 20:
        score -= 8
    if len(u) <= 10:
        score += 10
    if len(u) <= 8:
        score += 6
    return score, kind


async def check_one(client, username: str):  # type: ignore[no-untyped-def]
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
        if "NotOccupied" in name:
            return "FREE", None
        return "ERROR", f"{name}: {str(exc)[:50]}"


class Acct:
    def __init__(self, slot: int, client) -> None:  # type: ignore[no-untyped-def]
        self.slot = slot
        self.client = client
        self.ready_at = 0.0
        self.checks = 0


async def main() -> None:
    from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
    from handlechecker.shared.infrastructure.config import PROJECT_ROOT, get_settings

    pyrogram = importlib.import_module("pyrogram")
    settings = get_settings()
    sessions = load_sessions_with_slots()
    if ALLOW_SLOTS is not None:
        sessions = [(s, sess) for s, sess in sessions if s in ALLOW_SLOTS]
    if not sessions:
        print("❌ Sessiya topilmadi.")
        return

    print(
        f"📋 Platform-brend check | {len(sessions)} sessiya | "
        f"{len(CANDIDATES)} nomzod | delay {PER_ACCT_DELAY}s\n"
    )

    accts: list[Acct] = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_platform_{slot_no}",
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
            session_string=sess,
            in_memory=True,
            no_updates=True,
        )
        await c.start()
        accts.append(Acct(slot_no, c))

    free, fragment, taken, invalid, other = [], [], [], [], []
    ai = 0
    i = 0
    try:
        while i < len(CANDIDATES):
            username = CANDIDATES[i]
            now = time.monotonic()
            acct = None
            for _ in range(len(accts)):
                cand = accts[ai % len(accts)]
                ai += 1
                if cand.ready_at <= now:
                    acct = cand
                    break
            if acct is None:
                wait = min(a.ready_at for a in accts) - now
                await asyncio.sleep(max(wait, 0.5))
                continue

            state, extra = await check_one(acct.client, username)
            acct.checks += 1
            if state == "FLOOD":
                acct.ready_at = time.monotonic() + extra + COOLDOWN_PAD
                print(f"  ⏳ slot {acct.slot}: FloodWait {extra}s")
                continue

            acct.ready_at = time.monotonic() + PER_ACCT_DELAY
            i += 1
            score, kind = brand_score(username)
            tag = "🤖bot" if kind == "bot" else "📢ch/grp"

            if state == "FREE":
                free.append((username, score, kind))
                print(f"  🟢 @{username:24s} FREE   {tag}  score={score}")
            elif state == "FRAGMENT":
                fragment.append(username)
                print(f"  🟣 @{username:24s} FRAGMENT")
            elif state == "TAKEN":
                taken.append(username)
                print(f"  🔴 @{username:24s} TAKEN")
            elif state == "INVALID":
                invalid.append(username)
                print(f"  ⛔ @{username:24s} INVALID")
            else:
                other.append((username, extra))
                print(f"  ⚠️  @{username:24s} {extra}")
    finally:
        for a in accts:
            await a.client.stop()

    free_sorted = sorted(free, key=lambda x: (-x[1], len(x[0]), x[0]))
    top30 = free_sorted[:30]

    print("\n" + "═" * 56)
    print(
        f"🟢 FREE {len(free)} | 🟣 FRAGMENT {len(fragment)} | "
        f"🔴 TAKEN {len(taken)} | ⛔ INVALID {len(invalid)}"
    )
    print("\n🏆 TOP-30 FREE (brend balli bo'yicha):\n")
    for n, (u, sc, kind) in enumerate(top30, 1):
        tag = "bot" if kind == "bot" else "channel/group"
        print(f"  {n:2d}. @{u:24s}  score={sc:3d}  [{tag}]")

    out_dir = PROJECT_ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / "platform_usernames_results.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write("# Platform-brend username check\n")
        f.write(
            f"# candidates={len(CANDIDATES)} free={len(free)} "
            f"fragment={len(fragment)} taken={len(taken)}\n\n"
        )
        f.write("## TOP-30 FREE\n")
        for n, (u, sc, kind) in enumerate(top30, 1):
            f.write(f"{n}. @{u}  score={sc}  kind={kind}\n")
        f.write("\n## ALL FREE\n")
        for u, sc, kind in free_sorted:
            f.write(f"@{u}  score={sc}  kind={kind}\n")
        f.write("\n## FRAGMENT\n")
        f.writelines(f"@{u}\n" for u in fragment)
        f.write("\n## TAKEN\n")
        f.writelines(f"@{u}\n" for u in taken)
        f.write("\n## INVALID\n")
        f.writelines(f"@{u}\n" for u in invalid)
        if other:
            f.write("\n## ERROR\n")
            f.writelines(f"@{u}  {e}\n" for u, e in other)
    print(f"\n💾 {out}")


if __name__ == "__main__":
    asyncio.run(main())
