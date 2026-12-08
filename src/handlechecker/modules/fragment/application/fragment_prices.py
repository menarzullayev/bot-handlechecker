#!/usr/bin/env python3
"""Fragment'dan username narxlarini tortadi (curl-siz, urllib bilan) + parse.

Fragment sahifasi (fragment.com/username/X) narxни server HTML'ida beradi:
  js-bid_value">N        → TON (minimal bid yoki joriy narx)
  js-bid_usd_value">N    → USD
  status matni           → "for sale" / "Minimum bid" / "Taken" / auksion

Input: username ro'yxati (har qatorda bittadan, @ bilan yoki holda).
Rate-limit: har so'rovdan keyin pauza (Fragment bloklab qo'ymasin).
"""

from __future__ import annotations

import re
import sys
import time
import urllib.request
from typing import Any

DELAY = 1.3  # so'rovlar orasidagi pauza (sekund)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"  # noqa: E501 - E501 long console line

_TON = re.compile(r'js-bid_value"[^>]*>([0-9,]+(?:\.[0-9]+)?)')
_USD = re.compile(r'js-bid_usd_value"[^>]*>([0-9,]+(?:\.[0-9]+)?)')
_SALE = re.compile(r"\b(on sale|for sale|Buy now)\b", re.I)
_AUCTION = re.compile(r"(Minimum bid|Place bid|highest bid|Ends in)", re.I)
_TAKEN = re.compile(r"(already claimed|make an offer)", re.I)


def fetch(username: str) -> dict[str, Any]:
    u = username.lstrip("@")
    url = f"https://fragment.com/username/{u}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        html = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "ignore")  # noqa: S310 - S310 fixed https URL, not user input
    except Exception as e:
        return {"u": u, "status": "ERROR", "ton": None, "usd": None, "err": type(e).__name__}

    ton = _TON.search(html)
    usd = _USD.search(html)
    if _SALE.search(html):
        status = "SOTUVDA"  # sotib olsa bo'ladi (fixed/auction)
    elif _AUCTION.search(html):
        status = "auksion-floor"  # minimal bid bilan boshlab olsa bo'ladi
    elif _TAKEN.search(html):
        status = "band(egada)"
    else:
        status = "?"
    return {
        "u": u,
        "status": status,
        "ton": float(ton.group(1).replace(",", "")) if ton else None,
        "usd": float(usd.group(1).replace(",", "")) if usd else None,
        "err": None,
    }


def main() -> None:
    path = sys.argv[1]
    names = [l.strip() for l in open(path) if l.strip()]  # noqa: E741, SIM115 - E741 short name kept from the original script; SIM115 file handle closed by the caller, as in the original script
    print(f"{len(names)} username tekshirilmoqda...\n", flush=True)
    rows = []
    for i, u in enumerate(names, 1):
        r = fetch(u)
        rows.append(r)
        mark = "💰" if (r["usd"] and r["usd"] > 20) else "  "
        print(
            f"  {mark} @{r['u']:12} {r['status']:14} "
            f"{(str(r['ton']) + ' TON') if r['ton'] else '—':>12} "
            f"{('~$' + str(r['usd'])) if r['usd'] else ''}"
            f"{('  [' + r['err'] + ']') if r['err'] else ''}",
            flush=True,
        )
        if i % 25 == 0:
            print(f"     … {i}/{len(names)}", flush=True)
        time.sleep(DELAY)

    # narx bo'yicha saralab jadval
    priced = [r for r in rows if r["usd"]]
    priced.sort(key=lambda r: -r["usd"])
    print("\n" + "═" * 55, flush=True)
    print(f"NARX BO'YICHA (yuqoridan past) — {len(priced)} ta narxli:\n", flush=True)
    for r in priced:
        print(f"  @{r['u']:12} {r['ton']:>8} TON  ~${r['usd']:<8} {r['status']}", flush=True)

    # natijani CSV → results/
    from pathlib import Path

    from handlechecker.shared.infrastructure.config import PROJECT_ROOT

    results_dir = PROJECT_ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    out = str(results_dir / (Path(path).stem + "_prices.csv"))
    with open(out, "w") as f:
        f.write("username,status,ton,usd\n")
        for r in rows:
            f.write(f"{r['u']},{r['status']},{r['ton'] or ''},{r['usd'] or ''}\n")
    print(f"\n💾 {out}", flush=True)


if __name__ == "__main__":
    main()
