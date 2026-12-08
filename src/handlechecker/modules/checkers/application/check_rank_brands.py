#!/usr/bin/env python3
"""Rank* prefiksli brendlar: to'liq bandlik tekshiruvi."""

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
    ("Rankium", "rank + element — reyting moddasi"),
    ("Rankion", "rank + ion — reyting energiyasi"),
    ("Rankvex", "rank + vertex — reyting cho'qqisi"),
    ("Rankova", "rank + nova — yangi yulduz"),
    ("Rankora", "rank + ora — reyting maydoni"),
    ("Rankelo", "rank + elo — reyting tizimi"),
    ("Ranklyn", "rank + ly — zamonaviy qisqa"),
    ("Rankflow", "rank + flow — reyting oqimi"),
    ("Rankpath", "rank + path — o'sish yo'li"),
    ("Ranklab", "rank + lab — tajriba laboratoriyasi"),
    ("Rankforge", "rank + forge — kuch yaratish"),
    ("Rankpulse", "rank + pulse — jonli reyting"),
    ("Ranknova", "rank + nova — portlash, yangilik"),
    ("Ranknex", "rank + next — keyingi daraja"),
    ("Rankvant", "rank + avant — oldingi qator"),
    ("Rankapex", "rank + apex — cho'qqi"),
    ("Rankwise", "rank + wise — aqlli reyting"),
    ("Rankcore", "rank + core — reyting yadrosi"),
    ("Rankbase", "rank + base — poydevor"),
    ("Rankstride", "rank + stride — qadam, yurish"),
    ("Rankprime", "rank + prime — eng yuqori"),
    ("Rankscale", "rank + scale — o'sish shkalasi"),
    ("Rankvolt", "rank + volt — energiya"),
    ("Ranktera", "rank + terra — maydon"),
    ("Rankvox", "rank + vox — ovoz, jamiyat"),
    ("Rankstell", "rank + stellar — yulduzli"),
    ("Rankcraft", "rank + craft — hunarmandchilik"),
    ("Ranklyx", "rank + lyx — qisqa brend"),
    ("Ranknest", "rank + nest — uy/base"),
    ("Rankshift", "rank + shift — o'tish, tier"),
]

TLDS = (".uz", ".com", ".io", ".dev", ".app")
PER_ACCT_DELAY = float(__import__("os").environ.get("VIP_DELAY", "1.6"))
COOLDOWN_PAD = 3
_SLOTS_ENV = __import__("os").environ.get("VIP_SLOTS", "").strip()
ALLOW_SLOTS = {int(x) for x in _SLOTS_ENV.split(",") if x.strip()} if _SLOTS_ENV else None
CTX = ssl.create_default_context()


def slug(name: str) -> str:
    return name.lower()


def coin_slug(name: str) -> str:
    return slug(name) + "coin"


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

    tg_users: list[str] = []
    for name, _ in BRANDS:
        b = slug(name)
        c = coin_slug(name)
        for u in (b, c, f"{b}bot", f"{b}_bot", f"{c}bot"):
            if tg_valid(u) and u not in tg_users:
                tg_users.append(u)

    print(f"Rank* brendlar | {len(BRANDS)} nom | {len(tg_users)} TG handle\n")

    accts = []
    for slot_no, sess in sessions:
        c = pyrogram.Client(
            name=f"hc_rank_{slot_no}",
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
            session_string=sess,
            in_memory=True,
            no_updates=True,
        )
        await c.start()
        accts.append({"client": c, "ready_at": 0.0})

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
    finally:
        for a in accts:
            await a["client"].stop()

    report: list[dict[str, Any]] = []
    for name, meaning in BRANDS:
        b = slug(name)
        c = coin_slug(name)
        dom: dict[str, dict[str, Any]] = {}
        for tld in TLDS:
            d = b + tld
            has = domain_dns(d)
            dom[tld] = {"dns": has, "http": domain_http(d) if has else None}

        tg: dict[str, Any] = {
            "main": tg_results.get(b, "N/A"),
            "coin": tg_results.get(c, "N/A"),
            "bot": tg_results.get(f"{b}bot", tg_results.get(f"{b}_bot", "N/A")),
            "coinbot": tg_results.get(f"{c}bot", "N/A"),
        }
        score = 0
        if tg["main"] == "FREE":
            score += 50
        elif tg["main"] == "FRAGMENT":
            score += 15
        if tg["coin"] == "FREE":
            score += 30
        if tg["bot"] == "FREE":
            score += 10
        if tg["coinbot"] == "FREE":
            score += 5
        if not dom[".uz"]["dns"]:
            score += 15
        if not dom[".com"]["http"]:
            score += 5

        tier = (
            "A"
            if tg["main"] == "FREE" and tg["coin"] == "FREE"
            else ("B" if tg["main"] in ("FREE", "FRAGMENT") and tg["coin"] == "FREE" else "C")
        )
        report.append(
            {
                "brand": name,
                "meaning": meaning,
                "slug": b,
                "coin": c,
                "telegram": tg,
                "domains": dom,
                "score": score,
                "tier": tier,
            }
        )

    report.sort(key=lambda x: (-x["score"], x["brand"]))

    out = PROJECT_ROOT / "results" / "rank_brand_availability.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    tier_a = [r for r in report if r["tier"] == "A"]
    print("=" * 60)
    print(f"TIER A (main+coin FREE): {len(tier_a)}")
    for r in tier_a:
        uz = "uz✓" if not r["domains"][".uz"]["dns"] else "uz✗"
        com = (
            "com🌐"
            if r["domains"][".com"]["http"]
            else ("com-DNS" if r["domains"][".com"]["dns"] else "com✓")
        )
        print(f"  ★ {r['brand']:12s} @{r['slug']:14s} @{r['coin']:18s} {uz} {com}")

    print(f"\nTIER B: {sum(1 for r in report if r['tier'] == 'B')}")
    for r in report:
        if r["tier"] == "B":
            print(f"  ○ {r['brand']:12s} @{r['slug']}={r['telegram']['main']} coin=FREE")

    print(f"\nTIER C (zaif): {sum(1 for r in report if r['tier'] == 'C')}")
    for r in report:
        if r["tier"] == "C":
            print(f"  · {r['brand']:12s} @{r['slug']}={r['telegram']['main']}")

    print(f"\n💾 {out}")


if __name__ == "__main__":
    asyncio.run(main())
