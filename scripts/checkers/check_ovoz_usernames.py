#!/usr/bin/env python3
"""OpenBudget ovoz-ro'yxati brendi: MTProto check + TOP-20 FREE.

Telegram public username namespace bir — kanal/guruh/user uchun bir xil
`check_username`. Bot variantlari alohida (*bot / *_bot).
"""

from __future__ import annotations

import asyncio
import importlib
import re
import time
from pathlib import Path

# Mahsulot: ovozlar ro'yxati / Excel / PDF / tekshiruv (norasmiy yordamchi)
CHANNEL_GROUP = [
    # asosiy qisqa brend
    "ovozlist",
    "ovoz_list",
    "ovozlistuz",
    "ovozlist_uz",
    "ovozfayl",
    "ovoz_fayl",
    "ovozfile",
    "ovoz_file",
    "ovozroyxat",
    "ovoz_royxat",
    "ovozroyxati",
    "budgetfile",
    "budget_file",
    "budgetfayl",
    "ovozexcel",
    "ovoz_excel",
    "ovozpdf",
    "ovoz_pdf",
    "ovoztekshir",
    "ovoz_tekshir",
    "ovozhisobot",
    "ovoz_hisobot",
    "faylovoz",
    "fayl_ovoz",
    "listovoz",
    "list_ovoz",
    "ovozplus",
    "ovoz_plus",
    "ovozpro",
    "ovoz_pro",
    "ovozapp",
    "ovoz_app",
    "ovozhq",
    "ovoz_hq",
    "ovozuz",
    "ovoz_uz",
    "myovoz",
    "my_ovoz",
    "goovoz",
    "go_ovoz",
    "ovozdata",
    "ovozjadval",
    "ovoz_jadval",
    "ovozexport",
    "ovoz_export",
    "exportovoz",
    "pdfovoz",
    "pdf_ovoz",
    "excelovoz",
    "excel_ovoz",
    "royxatovoz",
    "royxat_ovoz",
    "ovozlarim",
    "ovozlar_uz",
    "ovozlarlist",
    "ovozlar_list",
    "tashabbusfayl",
    "tashabbuslist",
    "tashabbus_list",
    "ovozreport",
    "ovoz_report",
    "ovozhub",
    "ovoz_hub",
    "ovozclub",
    "ovoz_club",
    "ovozofficial",
    "ovoz_official",
    "theovozlist",
    "uzovozlist",
    "uz_ovozlist",
    "ovozlistapp",
    "ovozlist_app",
    "ovozfayluz",
    "ovozfayl_uz",
    "budgetfileuz",
    "budgetfile_uz",
    "ovozkitob",
    "ovoz_kitob",
    "ovozxujjat",
    "ovoz_xujjat",
    "ovozhujjat",
    "ovoz_hujjat",
    "ovozbase",
    "ovoz_base",
    "ovozbox",
    "ovoz_box",
    "ovozlab",
    "ovoz_lab",
    "ovozly",
    "getovoz",
    "get_ovoz",
    "findovoz",
    "find_ovoz",
    "checkovoz",
    "check_ovoz",
    "ovozcheck",
    "ovoz_check",
]

BOTS = [
    "ovozlistbot",
    "ovozlist_bot",
    "ovoz_list_bot",
    "ovozlistuzbot",
    "ovozlist_uz_bot",
    "ovozfaylbot",
    "ovozfayl_bot",
    "ovoz_fayl_bot",
    "ovozfilebot",
    "ovozfile_bot",
    "ovozroyxatbot",
    "ovozroyxat_bot",
    "budgetfilebot",
    "budgetfile_bot",
    "budget_file_bot",
    "ovozexcelbot",
    "ovozexcel_bot",
    "ovozpdfbot",
    "ovozpdf_bot",
    "ovoztekshirbot",
    "ovoztekshir_bot",
    "ovoz_tekshir_bot",
    "ovozhisobotbot",
    "ovozhisobot_bot",
    "faylovozbot",
    "fayl_ovoz_bot",
    "listovozbot",
    "list_ovoz_bot",
    "ovozplusbot",
    "ovoz_plus_bot",
    "ovozprobot",
    "ovoz_pro_bot",
    "ovozappbot",
    "ovoz_app_bot",
    "myovozbot",
    "my_ovoz_bot",
    "ovozuzbot",
    "ovoz_uz_bot",
    "ovozexportbot",
    "ovoz_export_bot",
    "checkovozbot",
    "check_ovoz_bot",
    "ovozcheckbot",
    "ovoz_check_bot",
    "tashabbusfaylbot",
    "tashabbuslistbot",
    "ovozjadvalbot",
    "ovoz_jadval_bot",
    "ovozlarimbot",
    "ovozlar_list_bot",
]

CANDIDATES = list(dict.fromkeys(CHANNEL_GROUP + BOTS))

PER_ACCT_DELAY = float(__import__("os").environ.get("VIP_DELAY", "2.5"))
COOLDOWN_PAD = 3
_SLOTS_ENV = __import__("os").environ.get("VIP_SLOTS", "").strip()
ALLOW_SLOTS = (
    {int(x) for x in _SLOTS_ENV.split(",") if x.strip()} if _SLOTS_ENV else None
)


def brand_score(u: str) -> tuple[int, str]:
    score = 0
    kind = "bot" if u.endswith("bot") else "channel_group"
    cores = (
        "ovozlist",
        "ovozfayl",
        "ovozfile",
        "ovozroyxat",
        "budgetfile",
        "ovoztekshir",
        "ovozexcel",
        "ovozpdf",
    )
    if u in cores:
        score += 100
    if u.replace("_", "") in cores:
        score += 70
    if any(c in u for c in cores):
        score += 35
    if u.startswith("ovoz") and not u.endswith("bot"):
        score += 25
    if u.endswith("bot") and any(c in u for c in cores):
        score += 50
    if "ovoz" in u:
        score += 20
    if any(
        x in u for x in ("list", "fayl", "file", "excel", "pdf", "royxat", "tekshir")
    ):
        score += 15
    if re.fullmatch(
        r"ovoz(list|fayl|file|royxat|excel|pdf|tekshir)(_uz|_app|_pro|_plus)?", u
    ):
        score += 25
    if u.endswith("_uz") or u.endswith("uz"):
        score += 8
    if any(x in u for x in ("_official", "_channel", "_group")):
        score += 6
    if re.search(r"\d", u):
        score -= 15
    if u.count("_") >= 2:
        score -= 8
    if len(u) > 18:
        score -= 10
    if len(u) <= 10:
        score += 12
    if len(u) <= 8:
        score += 8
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
        f"📋 Ovoz-brend check | {len(sessions)} sessiya | "
        f"{len(CANDIDATES)} nomzod | delay {PER_ACCT_DELAY}s\n"
    )

    accts: list[Acct] = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_ovoz_{slot_no}",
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
    out = out_dir / "ovoz_usernames_results.txt"
    with out.open("w", encoding="utf-8") as f:
        f.write("# Ovoz-brend username check\n")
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
