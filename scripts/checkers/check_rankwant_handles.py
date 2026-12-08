#!/usr/bin/env python3
"""RankWant platformasi uchun Telegram handle'lari — bandlik tekshiruvi.

Ikki narsa kerak:
  * KANAL — e'lonlar va musobaqa xabarlari uchun ommaviy nom
  * BOT — bildirishnomalar va Telegram orqali kirish (ADR-0016 dagi
    `TELEGRAM_BOT_USERNAME`). Telegram bot nomining `bot` bilan tugashini
    TALAB qiladi, shuning uchun ular alohida ro'yxatda.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import re
import time

PER_ACCT_DELAY = 3.0
COOLDOWN_PAD = 2.0

#: Kanal / asosiy nom uchun. Tartib — afzallik bo'yicha emas, oila bo'yicha.
CHANNELS: list[tuple[str, str]] = [
    ("rankwant", "brendning o'zi — eng qimmatlisi"),
    ("rank_want", "brend, ajratilgan"),
    ("rankwantuz", "brend + mamlakat"),
    ("rankwant_uz", "brend + mamlakat, ajratilgan"),
    ("rankwanthq", "shtab — rasmiy kanal uchun"),
    ("rankwantteam", "jamoa"),
    ("rankwantofficial", "rasmiy"),
    ("rankwantnews", "yangiliklar"),
    ("rankwantlive", "jonli musobaqalar"),
    ("rankwantclub", "hamjamiyat"),
    ("rankwantcp", "competitive programming"),
    ("rankwantapp", "ilova"),
    ("rankwantlab", "laboratoriya"),
    ("rankwantdev", "ishlab chiquvchilar"),
    ("rankwantolimpiada", "olimpiada yo'nalishi"),
    ("rankwantuzb", "brend + UZB"),
    ("wantrank", "teskari tartib"),
    ("rankuz", "qisqa"),
    ("qvant", "ichki valyuta nomi — juda qisqa, band bo'lishi ehtimoli katta"),
    ("qvantuz", "valyuta + mamlakat"),
    ("qvant_uz", "valyuta + mamlakat, ajratilgan"),
    ("qvantcoin", "valyuta, to'liq"),
    ("qvantcoinuz", "valyuta + mamlakat"),
    ("qvantlab", "valyuta + lab"),
    ("rankwantcommunity", "hamjamiyat, to'liq"),
    ("rankwantcontest", "musobaqalar"),
    ("rankwantarchive", "arxiv"),
    ("rankwantsupport", "yordam kanali"),
    ("rankwantstaff", "ichki staff kanali"),
    ("rankwantalerts", "ogohlantirishlar"),
]

#: Muhokama guruhi. Telegram'da kanalga bog'langan guruh odatda
#: `<kanal>_chat` bo'ladi — obunachi kanalni topsa, guruhni ham topadi.
#: O'zbekcha variantlar ham bor: registr tanlovi ham qaror.
DISCUSS: list[tuple[str, str]] = [
    ("rankwant_chat", "kanalga bog'langan guruh — Telegram konvensiyasi"),
    ("rankwantchat", "xuddi shu, chiziqchasiz"),
    ("rankwant_discuss", "muhokama, ochiq"),
    ("rankwantdiscuss", "muhokama, chiziqchasiz"),
    ("rankwant_talk", "suhbat"),
    ("rankwanttalk", "suhbat, chiziqchasiz"),
    ("rankwant_group", "guruh"),
    ("rankwantgroup", "guruh, chiziqchasiz"),
    ("rankwant_forum", "forum — Telegram forum rejimi uchun"),
    ("rankwantforum", "forum, chiziqchasiz"),
    ("rankwant_qa", "savol-javob"),
    ("rankwantqa", "savol-javob, chiziqchasiz"),
    ("rankwant_ask", "savol berish"),
    ("rankwantask", "savol berish, chiziqchasiz"),
    ("rankwant_help", "yordam"),
    ("rankwanthelp", "yordam, chiziqchasiz"),
    ("rankwant_suhbat", "o'zbekcha: suhbat"),
    ("rankwantsuhbat", "o'zbekcha: suhbat, chiziqchasiz"),
    ("rankwant_muhokama", "o'zbekcha: muhokama"),
    ("rankwantmuhokama", "o'zbekcha: muhokama, chiziqchasiz"),
    ("rankwant_savol", "o'zbekcha: savol"),
    ("rankwantsavol", "o'zbekcha: savol, chiziqchasiz"),
    ("rankwant_yordam", "o'zbekcha: yordam"),
    ("rankwantyordam", "o'zbekcha: yordam, chiziqchasiz"),
    ("rankwant_uz_chat", "guruh + mamlakat"),
    ("rankwantcpchat", "cp muhokamasi"),
    ("rankwant_cp", "cp, qisqa"),
    ("rankwanteditorial", "yechim tahlili muhokamasi"),
    ("rankwantsolutions", "yechimlar muhokamasi"),
    ("rankwantolympiad", "olimpiada muhokamasi"),
]

#: Bot nomlari — Telegram `bot` bilan tugashini talab qiladi.
BOTS: list[tuple[str, str]] = [
    ("rankwantbot", "asosiy bot"),
    ("rankwant_bot", "asosiy bot, ajratilgan"),
    ("rankwantuzbot", "bot + mamlakat"),
    ("rankwant_uz_bot", "bot + mamlakat, ajratilgan"),
    ("rankwantalertbot", "bildirishnoma boti"),
    ("rankwantnotifybot", "bildirishnoma boti"),
    ("rankwantjudgebot", "verdikt boti"),
    ("rankwantstaffbot", "staff boti"),
    ("qvantbot", "valyuta boti"),
    ("qvantuzbot", "valyuta boti + mamlakat"),
    ("rankwantloginbot", "kirish uchun (ADR-0016)"),
    ("rankwantauthbot", "kirish uchun"),
    ("rankwantcpbot", "cp boti"),
    ("rankwantcontestbot", "musobaqa boti"),
    ("rankbot_uz", "qisqa bot"),
]


def tg_valid(u: str) -> bool:
    """Telegram qoidasi: 5–32 belgi, harfdan boshlanadi, `_` bilan tugamaydi."""
    return (
        5 <= len(u) <= 32
        and bool(re.fullmatch(r"[a-z][a-z0-9_]{4,31}", u))
        and not u.endswith("_")
        and "__" not in u
    )


async def tg_check(client, username: str) -> str:  # type: ignore[no-untyped-def]
    errors = importlib.import_module("pyrogram.errors")
    try:
        ok = await client.check_username("me", username)
        return "FREE" if ok else "TAKEN"
    except errors.FloodWait as e:
        return f"FLOOD:{getattr(e, 'value', 30)}"
    except errors.UsernamePurchaseAvailable:
        # Fragment auksionida — texnik jihatdan bo'sh, lekin pullik.
        return "FRAGMENT"
    except errors.UsernameInvalid:
        return "INVALID"
    except errors.UsernameOccupied:
        return "TAKEN"
    except Exception as exc:  # noqa: BLE001
        if "NotOccupied" in type(exc).__name__:
            return "FREE"
        return f"ERR:{type(exc).__name__}"


async def main() -> None:
    from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
    from handlechecker.shared.infrastructure.config import PROJECT_ROOT, get_settings

    pyrogram = importlib.import_module("pyrogram")
    settings = get_settings()
    sessions = load_sessions_with_slots()
    if not sessions:
        raise SystemExit("Sessiya yo'q")

    todo = [(u, why, "guruh") for u, why in DISCUSS if tg_valid(u)]
    skipped = [u for u, _ in DISCUSS if not tg_valid(u)]
    if skipped:
        print(f"Qoidaga mos kelmadi: {skipped}")
    print(f"RankWant handle'lari | {len(todo)} nom | {len(sessions)} sessiya\n")

    accts = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_rw_{slot_no}",
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
            session_string=sess,
            in_memory=True,
            no_updates=True,
        )
        await c.start()
        accts.append({"client": c, "ready_at": 0.0})

    results: dict[str, str] = {}
    ai = i = 0
    try:
        while i < len(todo):
            username = todo[i][0]
            now = time.monotonic()
            acct = None
            for _ in range(len(accts)):
                cand = accts[ai % len(accts)]
                ai += 1
                if cand["ready_at"] <= now:
                    acct = cand
                    break
            if acct is None:
                await asyncio.sleep(max(min(a["ready_at"] for a in accts) - now, 0.5))
                continue
            st = await tg_check(acct["client"], username)
            if st.startswith("FLOOD:"):
                acct["ready_at"] = time.monotonic() + int(st.split(":")[1]) + COOLDOWN_PAD
                continue
            acct["ready_at"] = time.monotonic() + PER_ACCT_DELAY
            results[username] = st
            print(f"  {st:9} {username}")
            i += 1
    finally:
        for a in accts:
            await a["client"].stop()

    out = PROJECT_ROOT / "reports" / "rankwant-discuss.json"
    out.parent.mkdir(exist_ok=True)
    rows = [
        {"username": u, "kind": kind, "why": why, "status": results.get(u, "N/A")}
        for u, why, kind in todo
    ]
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    free = [r for r in rows if r["status"] == "FREE"]
    print(f"\nBO'SH: {len(free)} / {len(rows)}")
    for r in free:
        print(f"  {r['kind']:6} @{r['username']:24} {r['why']}")
    print(f"\nHisobot: {out}")


if __name__ == "__main__":
    asyncio.run(main())
