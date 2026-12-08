#!/usr/bin/env python3
"""GuardBot uchun custom emoji packlaridan (addemoji) emoji_id + base emoji ni oladi.

Har pack → [{emoji_id, base}]. base = DocumentAttributeCustomEmoji.alt.
Natija JSON faylga yoziladi (guardbot seed uchun).
"""

from __future__ import annotations

import asyncio
import importlib
import json
from pathlib import Path
from typing import Any

PACKS = ["tgmacicons", "TgAndroidIcons", "nowemoji", "RestrictedEmoji"]
OUT = Path("/home/nsn/Telegram/guardbot/scratchpad/emoji_packs.json")


async def main() -> None:
    from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
    from handlechecker.shared.infrastructure.config import get_settings

    pyrogram = importlib.import_module("pyrogram")
    raw = importlib.import_module("pyrogram.raw")
    settings = get_settings()

    sessions = load_sessions_with_slots()
    if not sessions:
        print("❌ Session yo'q")
        return
    slot, sess = sessions[0]
    client = pyrogram.Client(
        name=f"hc_{slot}",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=sess,
        in_memory=True,
        no_updates=True,
    )

    out: dict[str, Any] = {}
    async with client:
        for name in PACKS:
            try:
                res = await client.invoke(
                    raw.functions.messages.GetStickerSet(
                        stickerset=raw.types.InputStickerSetShortName(short_name=name),
                        hash=0,
                    )
                )
            except Exception as e:
                print(f"⚠️  {name}: {type(e).__name__} {str(e)[:60]}")
                out[name] = {"error": str(e)[:80], "items": []}
                continue

            items = []
            for d in res.documents:
                base = ""
                for attr in d.attributes:
                    if type(attr).__name__ == "DocumentAttributeCustomEmoji":
                        base = attr.alt or ""
                        break
                items.append({"emoji_id": str(d.id), "base": base})
            out[name] = {
                "title": getattr(res.set, "title", name),
                "count": getattr(res.set, "count", len(items)),
                "items": items,
            }
            print(f"✅ {name}: {len(items)} emoji  (title='{out[name]['title']}')")
            await asyncio.sleep(0.5)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")  # noqa: ASYNC240 - ASYNC240 one-shot operator script; blocking read is intended
    total = sum(len(v.get("items", [])) for v in out.values())
    print(f"\n💾 {OUT}  — jami {total} emoji")


if __name__ == "__main__":
    asyncio.run(main())
