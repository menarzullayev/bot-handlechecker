#!/usr/bin/env python3
"""Captcha botlarda /start + tasdiqlash tugmasini bosib javobni yig'adi."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from handlechecker.config import get_settings
from handlechecker.telegram.session_store import load_sessions_with_slots
from handlechecker.words.fetch import DEFAULT_DATA_DIR

CAPTCHA_BOTS = [
    "storybridgebot",
    "storylensbot",
    "storyzen_bot",
    "storyport_bot",
    "storytrackbot",
]

OUT_JSON = DEFAULT_DATA_DIR / "processed" / "story_bot_captcha_probe.json"
OUT_MD = DEFAULT_DATA_DIR / "processed" / "story_bot_captcha_analysis.md"

# Tugma matni bo'yicha fallback
BUTTON_HINTS = ("confirm", "continue", "start", "✅", "🚀")


def _msg_dict(msg: Any) -> dict[str, Any]:
    text = msg.text or msg.caption or ""
    row: dict[str, Any] = {"text": text[:2500], "message_id": msg.id}
    buttons: list[dict[str, str]] = []
    markup = msg.reply_markup
    if markup and getattr(markup, "inline_keyboard", None):
        for kb_row in markup.inline_keyboard:
            for b in kb_row:
                info = {"text": b.text or "", "type": "inline"}
                if getattr(b, "callback_data", None):
                    info["callback_data"] = str(b.callback_data)[:200]
                buttons.append(info)
    if markup and getattr(markup, "keyboard", None):
        for kb_row in markup.keyboard:
            for b in kb_row:
                buttons.append({"text": b.text or "", "type": "reply"})
    if buttons:
        row["buttons"] = buttons
    return row


def _pick_button(msgs: list[Any]) -> str | None:
    for msg in msgs:
        markup = msg.reply_markup
        if not markup or not getattr(markup, "keyboard", None):
            continue
        for kb_row in markup.keyboard:
            for b in kb_row:
                t = (b.text or "").strip()
                if t:
                    return t
    # matndan taxmin
    for msg in msgs:
        text = (msg.text or "").lower()
        for hint in BUTTON_HINTS:
            if hint.lower() in text:
                for msg2 in msgs:
                    markup = msg2.reply_markup
                    if markup and getattr(markup, "keyboard", None):
                        for kb_row in markup.keyboard:
                            for b in kb_row:
                                bt = (b.text or "").strip()
                                if hint.lower() in bt.lower() or "✅" in bt or "🚀" in bt:
                                    return bt
    return None


async def _bot_messages(app: Any, bot: str, limit: int = 6) -> list[Any]:
    out: list[Any] = []
    async for m in app.get_chat_history(bot, limit=limit):
        if m.from_user and m.from_user.is_bot:
            out.append(m)
    return list(reversed(out))


async def probe_one(app: Any, bot: str) -> dict[str, Any]:
    row: dict[str, Any] = {"username": bot, "steps": []}

    await app.send_message(bot, "/start")
    await asyncio.sleep(4)
    after_start = await _bot_messages(app, bot)
    row["steps"].append({"action": "/start", "messages": [_msg_dict(m) for m in after_start]})

    if not after_start:
        row["status"] = "no_reply_after_start"
        return row

    btn_text = _pick_button(after_start)
    if not btn_text:
        row["status"] = "no_button_found"
        return row

    row["clicked_button"] = btn_text
    await app.send_message(bot, btn_text)
    await asyncio.sleep(5)
    after_click = await _bot_messages(app, bot)
    # faqat yangi xabarlar — message_id > oxirgi start
    last_ids = {m.id for m in after_start}
    new_msgs = [m for m in after_click if m.id not in last_ids]
    row["steps"].append(
        {
            "action": f"click:{btn_text}",
            "messages": [_msg_dict(m) for m in (new_msgs or after_click[-2:])],
        }
    )
    row["status"] = "ok" if new_msgs or len(after_click) > len(after_start) else "no_change"
    return row


async def main() -> None:
    from pyrogram import Client

    sessions = load_sessions_with_slots()
    slot, session_string = sessions[0]
    settings = get_settings()

    app = Client(
        name="hc_captcha_probe",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=session_string,
        in_memory=True,
    )

    results: list[dict[str, Any]] = []
    await app.start()
    try:
        me = await app.get_me()
        print(f"slot={slot} user={me.first_name}")
        for i, bot in enumerate(CAPTCHA_BOTS):
            try:
                r = await probe_one(app, bot)
            except Exception as exc:
                r = {
                    "username": bot,
                    "status": "error",
                    "error": str(exc)[:400],
                    "error_code": str(getattr(exc, "ID", type(exc).__name__)),
                }
            results.append(r)
            print(
                f"[{i + 1}/{len(CAPTCHA_BOTS)}] @{bot} -> {r.get('status')} btn={r.get('clicked_button', '')}",
                flush=True,
            )
            await asyncio.sleep(3)
    finally:
        await app.stop()

    OUT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = ["# Captcha botlar — tugma bosilgandan keyin", ""]
    for r in results:
        lines.append(f"## @{r['username']} — {r.get('status')}")
        if r.get("clicked_button"):
            lines.append(f"- Bosilgan: `{r['clicked_button']}`")
        for step in r.get("steps") or []:
            lines.append(f"### {step['action']}")
            for m in step.get("messages") or []:
                t = (m.get("text") or "").replace("\n", " ")[:400]
                lines.append(f"- {t}")
                for b in m.get("buttons") or []:
                    lines.append(f"  - btn: `{b.get('text')}` ({b.get('type')})")
        if r.get("error"):
            lines.append(f"- Xato: {r['error']}")
        lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n{OUT_JSON}\n{OUT_MD}")


if __name__ == "__main__":
    asyncio.run(main())
