#!/usr/bin/env python3
"""Tezkino brend username'larini MTProto orqali tekshiradi.

Telegram public username namespace bir — kanal/guruh/user uchun bir xil
`check_username`. Bot variantlari alohida (*bot / *_bot).

Natija: FREE / FRAGMENT / TAKEN / INVALID + brend balli bo'yicha TOP-20 FREE.
"""

from __future__ import annotations

import asyncio
import importlib
import re
import time

# ── Nomzodlar: brend + kanal/guruh + bot ──────────────────────────────────
CHANNEL_GROUP = [
    # core brand
    "tezkino",
    "tez_kino",
    "tezkino_uz",
    "tezkinouz",
    "tezkino_tv",
    "tezkinotv",
    "tezkino_app",
    "tezkinoapp",
    "tezkino_official",
    "tezkino_official_uz",
    "tezkino_channel",
    "tezkino_group",
    "tezkino_club",
    "tezkino_hub",
    "tezkino_plus",
    "tezkino_pro",
    "tezkino_hq",
    "tezkino_hd",
    "tezkino_4k",
    "tezkino_films",
    "tezkino_kino",
    "tezkino_cinema",
    "tezkino_movies",
    "tezkino_serial",
    "tezkino_anime",
    "tezkino_watch",
    "tezkino_stream",
    "tezkino_online",
    "tezkino_media",
    "tezkino_player",
    "watch_tezkino",
    "go_tezkino",
    "my_tezkino",
    "the_tezkino",
    "uz_tezkino",
    "tezkino_uzb",
    "tezkino1",
    "tezkino01",
    "tezkino_1",
    # short / alt spellings
    "tezkin",
    "tezkinoo",
    "tezkinoo_uz",
    "tkino_uz",
    "tezfilm",
    "tezfilm_uz",
    "tezmovie",
    "tezmovie_uz",
    "kinotez",
    "kino_tez",
]

BOTS = [
    "tezkinobot",
    "tezkino_bot",
    "tezkino_uz_bot",
    "tezkinouzbot",
    "tezkinotvbot",
    "tezkino_tv_bot",
    "tezkinoappbot",
    "tezkino_app_bot",
    "tezkino_official_bot",
    "watch_tezkino_bot",
    "tezkino_films_bot",
    "tezkino_stream_bot",
    "tezkino_player_bot",
    "tezfilmbot",
    "tezfilm_bot",
    "tezmoviebot",
    "tezmovie_bot",
    "kinotezbot",
    "kino_tez_bot",
    "uz_tezkino_bot",
]

# TezKinoTop mazmuni — "top" / ranking / best
TOP_CHANNEL_GROUP = [
    "tezkinotop",
    "tezkino_top",
    "tez_kino_top",
    "tezkinotop_uz",
    "tezkinotopuz",
    "tezkino_top_uz",
    "tezkino_topuz",
    "tezkinotop_tv",
    "tezkinotoptv",
    "tezkinotop_app",
    "tezkinotopapp",
    "tezkinotop_official",
    "tezkinotop_channel",
    "tezkinotop_group",
    "tezkinotop_club",
    "tezkinotop_hub",
    "tezkinotop_plus",
    "tezkinotop_pro",
    "tezkinotop_hq",
    "tezkinotop_hd",
    "tezkinotop_films",
    "tezkinotop_kino",
    "tezkinotop_cinema",
    "tezkinotop_movies",
    "tezkinotop_serial",
    "tezkinotop_watch",
    "tezkinotop_stream",
    "tezkinotop_online",
    "tezkinotop_media",
    "tezkinotop_player",
    "top_tezkino",
    "toptezkino",
    "top_tezkino_uz",
    "toptezkinouz",
    "the_tezkinotop",
    "uz_tezkinotop",
    "my_tezkinotop",
    "go_tezkinotop",
    "watch_tezkinotop",
    "teztopkino",
    "tez_top_kino",
    "topkino_tez",
    "kinotoptez",
    "kino_top_tez",
    "tezkino_best",
    "best_tezkino",
    "tezkino_hit",
    "hit_tezkino",
    "tezkino_tops",
    "tops_tezkino",
    "tezkinotop1",
    "tezkinotop01",
]

TOP_BOTS = [
    "tezkinotopbot",
    "tezkino_top_bot",
    "tezkinotop_bot",
    "tezkinotopuzbot",
    "tezkinotop_uz_bot",
    "tezkino_top_uz_bot",
    "tezkinotoptvbot",
    "tezkinotop_tv_bot",
    "tezkinotopappbot",
    "tezkinotop_app_bot",
    "tezkinotop_official_bot",
    "top_tezkino_bot",
    "toptezkinobot",
    "toptezkinobot_uz",
    "watch_tezkinotop_bot",
    "tezkinotop_films_bot",
    "tezkinotop_stream_bot",
    "tezkinotop_player_bot",
    "best_tezkino_bot",
    "tezkino_best_bot",
    "hit_tezkino_bot",
    "teztopkinobot",
    "tez_top_kino_bot",
]

_SET = __import__("os").environ.get("TEZKINO_SET", "all").strip().lower()
if _SET == "top":
    CANDIDATES = list(dict.fromkeys(TOP_CHANNEL_GROUP + TOP_BOTS))
elif _SET == "base":
    CANDIDATES = list(dict.fromkeys(CHANNEL_GROUP + BOTS))
else:
    CANDIDATES = list(dict.fromkeys(CHANNEL_GROUP + BOTS + TOP_CHANNEL_GROUP + TOP_BOTS))

PER_ACCT_DELAY = float(__import__("os").environ.get("VIP_DELAY", "2.5"))
COOLDOWN_PAD = 3
_SLOTS_ENV = __import__("os").environ.get("VIP_SLOTS", "").strip()
ALLOW_SLOTS = {int(x) for x in _SLOTS_ENV.split(",") if x.strip()} if _SLOTS_ENV else None


def brand_score(u: str) -> tuple[int, str]:
    """Yuqori ball = yaxshiroq. Botlarga alohida teg."""
    score = 0
    kind = "bot" if u.endswith("bot") else "channel_group"
    if u == "tezkino":
        score += 100
    if u == "tezkinotop":
        score += 100
    if u in ("tezkino_top", "top_tezkino", "toptezkino"):
        score += 90
    if "tezkinotop" in u:
        score += 45
    elif u.startswith("tezkino") and not u.endswith("bot"):
        score += 40
    if "tezkino" in u:
        score += 30
    if "top" in u and "tezkino" in u:
        score += 20
    if u.endswith("bot") and ("tezkino" in u or "tezkinotop" in u):
        score += 50
    if re.fullmatch(r"tezkino(_uz|_tv|_app|_hq|_hd|_pro|_plus)?", u):
        score += 25
    if re.fullmatch(r"tezkinotop(_uz|_tv|_app|_hq|_hd|_pro|_plus)?", u):
        score += 25
    if any(x in u for x in ("_official", "_channel", "_group")):
        score += 10
    # penalize noise
    if re.search(r"\d", u):
        score -= 15
    if u.count("_") >= 2:
        score -= 8
    if len(u) > 18:
        score -= 10
    if len(u) <= 10:
        score += 10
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
        f"🎬 Tezkino check | {len(sessions)} sessiya | "
        f"{len(CANDIDATES)} nomzod | delay {PER_ACCT_DELAY}s\n"
    )

    accts: list[Acct] = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_tezkino_{slot_no}",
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
    top20 = free_sorted[:20]

    print("\n" + "═" * 56)
    print(
        f"🟢 FREE {len(free)} | 🟣 FRAGMENT {len(fragment)} | "
        f"🔴 TAKEN {len(taken)} | ⛔ INVALID {len(invalid)}"
    )
    print("\n🏆 TOP-20 FREE (brend balli bo'yicha):\n")
    for n, (u, sc, kind) in enumerate(top20, 1):
        tag = "bot" if kind == "bot" else "channel/group"
        print(f"  {n:2d}. @{u:24s}  score={sc:3d}  [{tag}]")

    out_dir = PROJECT_ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    suffix = "top" if _SET == "top" else ("base" if _SET == "base" else "all")
    out = out_dir / f"tezkino_usernames_results_{suffix}.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write(f"# Tezkino username check (set={suffix})\n")
        f.write(
            f"# candidates={len(CANDIDATES)} free={len(free)} "
            f"fragment={len(fragment)} taken={len(taken)}\n\n"
        )
        f.write("## TOP-20 FREE\n")
        for n, (u, sc, kind) in enumerate(top20, 1):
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
