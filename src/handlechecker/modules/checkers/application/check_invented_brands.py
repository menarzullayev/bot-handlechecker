#!/usr/bin/env python3
"""30 ixtiro brend: MTProto + coin + bot tekshiruvi."""

from __future__ import annotations

import asyncio
import importlib
import json
import re
import socket
import ssl
import time
import urllib.request
from typing import Any

BRANDS = [
    ("Solvion", "solve + ion — yechish, harakat"),
    ("Rankova", "rank + nova — reyting, yangi yulduz"),
    ("Codence", "code + cadence — kod ritmi"),
    ("Alventis", "algorithm + invent — algoritm ixtiro"),
    ("Praxion", "praxis + ion — amaliyot, fan"),
    ("Logvex", "logic + vertex — mantiq, nuqta"),
    ("Verion", "verify + ion — tekshiruv, hakam"),
    ("Rankium", "rank + element — reyting moddasi"),
    ("Solvora", "solve + ora — yechim maydoni"),
    ("Codestra", "code + orchestra — kod simfoniyasi"),
    ("Rankelo", "rank + elo — reyting tizimi"),
    ("Strivion", "strive + ion — intilish, musobaqa"),
    ("Questor", "quest + or — topshiriq beruvchi"),
    ("Solveta", "solve + eta — yechim darajasi"),
    ("Alventa", "invent + algorithm — ixtirochan algo"),
    ("Rankion", "rank + ion — reyting energiyasi"),
    ("Codion", "code + ion — kod zarrasi"),
    ("Logion", "logic + ion — mantiq oqimi"),
    ("Praxel", "praxis + el — amaliy element"),
    ("Verlux", "verify + lux — tekshiruv nur"),
    ("Solvant", "solve + avant — yechim oldinda"),
    ("Rankora", "rank + ora — reyting arenasi"),
    ("Tenovar", "tenacious + nova — qat'iyat, yangilik"),
    ("Solvyn", "solve + core — yechim yadrosi"),
    ("Rankvex", "rank + vertex — reyting cho'qqisi"),
    ("Algion", "algo + ion — algoritm oqimi"),
    ("Veriqo", "verify + IQ — tekshiruv + intellekt"),
    ("Casetra", "case + tra — test case yo'li"),
    ("Solvix", "solve + ix — yechim indeksi"),
    ("Praxora", "praxis + ora — amaliyot maydoni"),
]

TLDS = (".uz", ".com", ".io", ".dev", ".app")
PER_ACCT_DELAY = float(__import__("os").environ.get("VIP_DELAY", "1.8"))
COOLDOWN_PAD = 3
_SLOTS_ENV = __import__("os").environ.get("VIP_SLOTS", "").strip()
ALLOW_SLOTS = {int(x) for x in _SLOTS_ENV.split(",") if x.strip()} if _SLOTS_ENV else None
CTX = ssl.create_default_context()


def slug(name: str) -> str:
    return name.lower()


def coin_slug(name: str) -> str:
    s = slug(name)
    # qisqa coin: Robo→robocoin, KEP→kepcoin; 7+ harfda to'liq prefix
    if len(s) <= 6:
        return s + "coin"
    # uzun brendda qisqartma: solvion → solvcoin yoki solvioncoin
    return s + "coin"


def short_coin_slug(name: str) -> str:
    s = slug(name)
    cuts = {
        "solvion": "solvcoin",
        "rankova": "rankcoin",
        "codence": "codecoin",
        "alventis": "alvcoin",
        "praxion": "praxcoin",
        "logvex": "logcoin",
        "verion": "vercoin",
        "rankium": "rankcoin",
        "solvora": "solvcoin",
        "codestra": "codecoin",
        "rankelo": "rankcoin",
        "strivion": "strivcoin",
        "questor": "questcoin",
        "solveta": "solvcoin",
        "alventa": "alvcoin",
        "rankion": "rankcoin",
        "codion": "codecoin",
        "logion": "logcoin",
        "praxel": "praxcoin",
        "verlux": "vercoin",
        "solvant": "solvcoin",
        "rankora": "rankcoin",
        "tenovar": "tenocoin",
        "solvyn": "solvcoin",
        "rankvex": "rankcoin",
        "algion": "algcoin",
        "veriqo": "vericoin",
        "casetra": "casecoin",
        "solvix": "solvcoin",
        "praxora": "praxcoin",
    }
    return cuts.get(s, s[:5] + "coin")


def tg_valid(u: str) -> bool:
    return 5 <= len(u) <= 32 and bool(re.fullmatch(r"[a-z][a-z0-9_]{4,31}", u))


def domain_dns(domain: str) -> bool:
    try:
        socket.gethostbyname(domain)
        return True
    except OSError:
        return False


def domain_http(domain: str) -> str | None:
    for scheme in ("https", "http"):
        try:
            req = urllib.request.Request(  # noqa: S310 - S310 fixed https URL, not user input
                f"{scheme}://{domain}/", headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=5, context=CTX) as r:  # noqa: S310 - S310 fixed https URL, not user input
                return f"{scheme}:{r.status}"
        except Exception:  # noqa: S110 - S110 best-effort step: the error is ignored on purpose
            pass
    return None


async def tg_check(client: Any, username: str) -> Any:
    errors = importlib.import_module("pyrogram.errors")
    try:
        ok = await client.check_username("me", username)
        return "FREE" if ok else "TAKEN"
    except errors.FloodWait as e:
        return f"FLOOD:{getattr(e, 'value', 30)}"
    except errors.UsernamePurchaseAvailable:
        return "FRAGMENT"
    except errors.UsernameInvalid:
        return "INVALID"
    except errors.UsernameOccupied:
        return "TAKEN"
    except Exception as exc:
        if "NotOccupied" in type(exc).__name__:
            return "FREE"
        return f"ERR:{type(exc).__name__}"


async def main() -> None:
    from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
    from handlechecker.shared.infrastructure.config import PROJECT_ROOT, get_settings

    pyrogram = importlib.import_module("pyrogram")
    settings = get_settings()
    sessions = load_sessions_with_slots()
    if ALLOW_SLOTS is not None:
        sessions = [(s, sess) for s, sess in sessions if s in ALLOW_SLOTS]
    if not sessions:
        raise SystemExit("Sessiya yo'q")

    # Telegram nomzodlar
    tg_users: list[str] = []
    for name, _ in BRANDS:
        b = slug(name)
        c = coin_slug(name)
        sc = short_coin_slug(name)
        for u in (b, c, sc, f"{b}bot", f"{b}_bot", f"{c}bot", f"{sc}bot"):
            if tg_valid(u) and u not in tg_users:
                tg_users.append(u)

    print(f"Telegram: {len(tg_users)} handle, {len(sessions)} sessiya\n")

    accts = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_inv_{slot_no}",
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
            session_string=sess,
            in_memory=True,
            no_updates=True,
        )
        await c.start()
        accts.append({"slot": slot_no, "client": c, "ready_at": 0.0})

    tg_results: dict[str, str] = {}
    ai = 0
    i = 0
    try:
        while i < len(tg_users):
            u = tg_users[i]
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
            st = await tg_check(acct["client"], u)
            if st.startswith("FLOOD:"):
                acct["ready_at"] = time.monotonic() + int(st.split(":")[1]) + COOLDOWN_PAD
                continue
            acct["ready_at"] = time.monotonic() + PER_ACCT_DELAY
            tg_results[u] = st
            i += 1
            icon = {"FREE": "🟢", "TAKEN": "🔴", "FRAGMENT": "🟣", "INVALID": "⛔"}.get(
                st.split(":")[0], "⚠️"
            )
            if i % 20 == 0 or st == "FREE":
                print(f"  {icon} @{u} {st}")
    finally:
        for a in accts:
            await a["client"].stop()

    print("\nDomen tekshiruvi...\n")
    report: list[dict[str, Any]] = []
    for name, meaning in BRANDS:
        b = slug(name)
        c = coin_slug(name)
        sc = short_coin_slug(name)
        dom: dict[str, dict[str, Any]] = {}
        for tld in TLDS:
            d = b + tld
            has = domain_dns(d)
            dom[tld] = {"dns": has, "http": domain_http(d) if has else None}

        row: dict[str, Any] = {
            "brand": name,
            "meaning": meaning,
            "slug": b,
            "coin_full": c,
            "coin_short": sc,
            "telegram": {
                "main": tg_results.get(b, "N/A"),
                "coin_full": tg_results.get(c, "N/A"),
                "coin_short": tg_results.get(sc, "N/A"),
                "bot": tg_results.get(f"{b}bot", tg_results.get(f"{b}_bot", "N/A")),
                "coinbot": tg_results.get(f"{sc}bot", tg_results.get(f"{c}bot", "N/A")),
            },
            "domains": dom,
        }
        # scoring
        tg = row["telegram"]
        score = 0
        if tg["main"] == "FREE":
            score += 40
        elif tg["main"] == "FRAGMENT":
            score += 10
        if tg["coin_short"] == "FREE" or tg["coin_full"] == "FREE":
            score += 25
        if tg["bot"] == "FREE":
            score += 15
        if tg["coinbot"] == "FREE":
            score += 10
        if not dom[".uz"]["dns"]:
            score += 15
        if not dom[".com"]["dns"]:
            score += 10
        if dom[".uz"]["dns"] and not dom[".uz"]["http"]:
            score += 5
        row["score"] = score
        row["clean"] = (
            tg["main"] in ("FREE",)
            and (tg["coin_short"] == "FREE" or tg["coin_full"] == "FREE")
            and not dom[".com"]["http"]
            and not dom[".io"]["http"]
        )
        report.append(row)

    report.sort(key=lambda x: -x["score"])

    out_dir = PROJECT_ROOT / "results"
    out_dir.mkdir(exist_ok=True)
    txt = out_dir / "invented_brand_availability.txt"
    js = out_dir / "invented_brand_availability.json"

    with txt.open("w", encoding="utf-8") as f:
        f.write("# 30 ixtiro brend — bandlik tekshiruvi\n\n")
        for r in report:
            tg = r["telegram"]
            f.write(f"## {r['brand']} ({r['meaning']})\n")
            f.write(f"score={r['score']} clean={r['clean']}\n")
            f.write(f"  @{r['slug']:18s} {tg['main']}\n")
            f.write(f"  @{r['coin_full']:18s} {tg['coin_full']}\n")
            f.write(f"  @{r['coin_short']:18s} {tg['coin_short']}\n")
            f.write(f"  @{r['slug']}bot{' ' * (14 - len(r['slug']))} {tg['bot']}\n")
            for tld in TLDS:
                d = r["domains"][tld]
                st = "DNS+site" if d["http"] else ("DNS" if d["dns"] else "bo'sh")
                f.write(f"  {r['slug']}{tld:6s} {st}\n")
            f.write("\n")

    js.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    clean = [r for r in report if r["clean"]]
    top = [r for r in report if r["score"] >= 50][:15]

    print("=" * 60)
    print(f"CLEAN (main+coin FREE, .com/.io saytsiz): {len(clean)}")
    for r in clean:
        print(f"  ★ {r['brand']:12s} @{r['slug']} + {r['coin_short']}")
    print(f"\nTOP score (>=50): {len(top)}")
    for r in top[:12]:
        tg = r["telegram"]
        uz = "uz✓" if not r["domains"][".uz"]["dns"] else "uz✗"
        print(
            f"  {r['score']:3d} {r['brand']:12s} @{r['slug']:12s} {tg['main']:8s} "
            f"coin={r['coin_short']}({tg['coin_short']}) {uz}"
        )
    print(f"\n💾 {txt}\n💾 {js}")


if __name__ == "__main__":
    asyncio.run(main())
