#!/usr/bin/env python3
"""Global brend nomlari + coin prefix: MTProto check_username."""

from __future__ import annotations

import asyncio
import importlib
import re
import time

CORE = [
    "nexa",
    "teniq",
    "tenicoin",
    "alvex",
    "alvcoin",
    "kova",
    "kovacoin",
    "strivo",
    "strivocoin",
    "verilo",
    "verilocoin",
    "rivo",
    "rivocoin",
    "solvon",
    "solvoncoin",
    "orin",
    "orincoin",
    "plex",
    "plexcoin",
    "vanta",
    "vantacoin",
    "codiva",
    "codivacoin",
    "rankel",
    "rankelcoin",
    "novra",
    "novracoin",
    "axiom",
    "axiomcoin",
    "praxis",
    "praxiscoin",
    "logis",
    "logiscoin",
    "calder",
    "caldercoin",
    "meridian",
    "mericoin",
    "stacklane",
    "stackcoin",
    "runloop",
    "runcoin",
    "caseflow",
    "casecoin",
    "olympix",
    "olympra",
    "olymiq",
    "zeno",
    "zenocoin",
    "lumen",
    "lumencoin",
]

SUFFIXES = ["", "_official", "_app", "_hub"]

CHANNEL_GROUP: list[str] = []
for base in CORE:
    for suf in SUFFIXES:
        u = f"{base}{suf}" if suf else base
        if 5 <= len(u) <= 32 and re.fullmatch(r"[a-z][a-z0-9_]{4,31}", u):
            CHANNEL_GROUP.append(u)

BOTS: list[str] = []
for base in CORE:
    for u in (f"{base}bot", f"{base}_bot"):
        if 5 <= len(u) <= 32 and re.fullmatch(r"[a-z][a-z0-9_]{4,31}", u):
            BOTS.append(u)

CANDIDATES = list(dict.fromkeys(CHANNEL_GROUP + BOTS))

PER_ACCT_DELAY = float(__import__("os").environ.get("VIP_DELAY", "2.0"))
COOLDOWN_PAD = 3
_SLOTS_ENV = __import__("os").environ.get("VIP_SLOTS", "").strip()
ALLOW_SLOTS = (
    {int(x) for x in _SLOTS_ENV.split(",") if x.strip()} if _SLOTS_ENV else None
)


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


async def main() -> None:
    from handlechecker.config import PROJECT_ROOT, get_settings
    from handlechecker.telegram.session_store import load_sessions_with_slots

    pyrogram = importlib.import_module("pyrogram")
    settings = get_settings()
    sessions = load_sessions_with_slots()
    if ALLOW_SLOTS is not None:
        sessions = [(s, sess) for s, sess in sessions if s in ALLOW_SLOTS]
    if not sessions:
        print("❌ Sessiya topilmadi.")
        return

    print(
        f"📋 Global brend check | {len(sessions)} sessiya | {len(CANDIDATES)} nomzod\n"
    )

    accts: list[Acct] = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_global_{slot_no}",
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
            session_string=sess,
            in_memory=True,
            no_updates=True,
        )
        await c.start()
        accts.append(Acct(slot_no, c))

    results: dict[str, str] = {}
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
            if state == "FLOOD":
                acct.ready_at = time.monotonic() + extra + COOLDOWN_PAD
                print(f"  ⏳ FloodWait {extra}s")
                continue

            acct.ready_at = time.monotonic() + PER_ACCT_DELAY
            i += 1
            results[username] = state
            icon = {"FREE": "🟢", "TAKEN": "🔴", "FRAGMENT": "🟣", "INVALID": "⛔"}.get(
                state, "⚠️"
            )
            print(f"  {icon} @{username:22s} {state}")
    finally:
        for a in accts:
            await a.client.stop()

    out_dir = PROJECT_ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / "global_brand_usernames_results.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write("# Global brand username check\n\n")
        for u in CANDIDATES:
            f.write(f"@{u}\t{results.get(u, '?')}\n")
    print(f"\n💾 {out}")


if __name__ == "__main__":
    asyncio.run(main())
