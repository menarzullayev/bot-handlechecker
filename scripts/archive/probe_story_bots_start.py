#!/usr/bin/env python3
"""Story botlar ro'yxatiga /start yuborib javoblarni yig'adi."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

from handlechecker.config import get_settings
from handlechecker.telegram.session_store import load_sessions_with_slots
from handlechecker.words.fetch import DEFAULT_DATA_DIR

OUT_DIR = DEFAULT_DATA_DIR / "processed"
LIST_PATH = OUT_DIR / "story_bot_username_taken_at.txt"
REPORT_JSON = OUT_DIR / "story_bot_probe_report.json"
REPORT_MD = OUT_DIR / "story_bot_probe_analysis.md"


def _load_bots(path: Path) -> list[str]:
    out: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out.append(line.lstrip("@").lower())
    return out


def _msg_to_dict(msg: Any) -> dict[str, Any]:
    text = msg.text or msg.caption or ""
    row: dict[str, Any] = {
        "message_id": msg.id,
        "text": text[:2000],
        "has_photo": bool(msg.photo),
        "has_video": bool(msg.video),
        "has_document": bool(msg.document),
    }
    buttons: list[dict[str, str]] = []
    markup = msg.reply_markup
    if markup and getattr(markup, "inline_keyboard", None):
        for kb_row in markup.inline_keyboard:
            for b in kb_row:
                info: dict[str, str] = {"text": b.text or ""}
                if getattr(b, "callback_data", None):
                    info["type"] = "callback"
                    info["data"] = str(b.callback_data)[:120]
                elif getattr(b, "url", None):
                    info["type"] = "url"
                    info["url"] = b.url or ""
                elif getattr(b, "web_app", None):
                    info["type"] = "web_app"
                    info["url"] = getattr(b.web_app, "url", "") or ""
                else:
                    info["type"] = "other"
                buttons.append(info)
    if markup and getattr(markup, "keyboard", None):
        for kb_row in markup.keyboard:
            for b in kb_row:
                buttons.append({"text": b.text or "", "type": "reply"})
    if buttons:
        row["buttons"] = buttons
        row["button_count"] = len(buttons)
    return row


def _classify(text: str, buttons: list[dict[str, str]]) -> dict[str, Any]:
    low = text.lower()
    btn_text = " ".join(b.get("text", "") for b in buttons).lower()
    combined = low + " " + btn_text

    def has(*words: str) -> bool:
        return any(w in combined for w in words)

    features = {
        "download_story": has("story", "stories", "historia", "истори", "hikoya")
        and has("download", "save", "saver", "yukla", "скач", "grab", "get", "olish"),
        "link_input": has("link", "url", "username", "user", "profil", "profile", "@", "havola"),
        "premium_paid": has(
            "premium", "vip", "paid", "subscribe", "stars", "ton", "payment", "obuna"
        ),
        "language_menu": has("language", "til", "lang", "рус", "english", "o'zbek"),
        "help_menu": has("help", "yordam", "qollanma", "guide", "faq"),
        "channel_required": has("channel", "kanal", "join", "azo", "subscribe"),
        "inline_keyboard": bool(buttons),
        "mentions_telegram_story": has("telegram story", "tg story", "insta")
        or "story" in combined,
    }
    langs = []
    if has("рус", "скачать", "истори"):
        langs.append("ru")
    if has("english", "download", "send me"):
        langs.append("en")
    if has("o'zbek", "yuklab", "yordam", "salom"):
        langs.append("uz")
    if has("portugu", "baixar", "historia"):
        langs.append("pt")
    if has("فار", "عرب"):
        langs.append("ar")
    return {"features": features, "langs_guess": langs}


async def probe_bots(
    bots: list[str],
    *,
    slot: int = 1,
    delay_sec: float = 4.0,
    wait_sec: float = 5.0,
) -> list[dict[str, Any]]:
    from pyrogram import Client

    sessions = load_sessions_with_slots()
    session_map = {s: v for s, v in sessions}
    if slot not in session_map:
        slot, session_string = sessions[0]
    else:
        session_string = session_map[slot]

    settings = get_settings()
    if not settings.telegram_configured:
        raise RuntimeError("TELEGRAM_API_ID / TELEGRAM_API_HASH kerak")

    app = Client(
        name="hc_story_probe",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=session_string,
        in_memory=True,
    )

    results: list[dict[str, Any]] = []
    await app.start()
    try:
        for i, bot in enumerate(bots):
            row: dict[str, Any] = {"username": bot, "index": i + 1}
            t0 = time.perf_counter()
            try:
                await app.send_message(bot, "/start")
                await asyncio.sleep(wait_sec)
                msgs: list[Any] = []
                async for m in app.get_chat_history(bot, limit=8):
                    if m.from_user and m.from_user.is_bot:
                        msgs.append(m)
                if not msgs:
                    row["status"] = "no_reply"
                else:
                    parsed = [_msg_to_dict(m) for m in reversed(msgs[:3])]
                    row["status"] = "ok"
                    row["messages"] = parsed
                    main = parsed[-1]
                    cls = _classify(main.get("text", ""), main.get("buttons") or [])
                    row["analysis"] = cls
                    row["reply_count"] = len(msgs)
            except Exception as exc:
                err = str(exc)
                code = getattr(exc, "ID", type(exc).__name__)
                row["status"] = "error"
                row["error"] = err[:500]
                row["error_code"] = str(code)
            row["elapsed_sec"] = round(time.perf_counter() - t0, 2)
            results.append(row)
            print(
                f"[{i + 1}/{len(bots)}] @{bot} -> {row['status']}"
                + (f" ({row.get('error_code')})" if row.get("error_code") else ""),
                flush=True,
            )
            if delay_sec > 0 and i + 1 < len(bots):
                await asyncio.sleep(delay_sec)
    finally:
        await app.stop()
    return results


def _write_analysis(results: list[dict[str, Any]]) -> None:
    ok = [r for r in results if r.get("status") == "ok"]
    no_reply = [r for r in results if r.get("status") == "no_reply"]
    errors = [r for r in results if r.get("status") == "error"]

    feat_counts: dict[str, int] = {}
    lang_counts: dict[str, int] = {}
    patterns: list[str] = []

    for r in ok:
        feats = (r.get("analysis") or {}).get("features") or {}
        for k, v in feats.items():
            if v:
                feat_counts[k] = feat_counts.get(k, 0) + 1
        for lang in (r.get("analysis") or {}).get("langs_guess") or []:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    lines = [
        "# Story botlar — /start tahlili",
        "",
        f"Jami tekshirilgan: **{len(results)}**",
        f"- Javob bergan: **{len(ok)}**",
        f"- Javobsiz: **{len(no_reply)}**",
        f"- Xato: **{len(errors)}**",
        "",
        "## Umumiy xususiyatlar (nechta botda bor)",
        "",
    ]
    for k, v in sorted(feat_counts.items(), key=lambda x: -x[1]):
        lines.append(f"- `{k}`: {v}/{len(ok)}")

    if lang_counts:
        lines += ["", "## Til taxmini", ""]
        for lang, v in sorted(lang_counts.items(), key=lambda x: -x[1]):
            lines.append(f"- {lang}: {v}")

    lines += ["", "## Har bir bot", ""]
    for r in results:
        u = r["username"]
        st = r["status"]
        lines.append(f"### @{u} — {st}")
        if st == "ok" and r.get("messages"):
            main = r["messages"][-1]
            text = (main.get("text") or "").replace("\n", " ")[:300]
            lines.append(f"- Matn: {text}")
            btns = main.get("buttons") or []
            if btns:
                labels = ", ".join(f"`{b.get('text', '')[:40]}`" for b in btns[:8])
                lines.append(f"- Tugmalar ({len(btns)}): {labels}")
            feats = (r.get("analysis") or {}).get("features") or {}
            active = [k for k, v in feats.items() if v]
            if active:
                lines.append(f"- Feature: {', '.join(active)}")
        elif st == "error":
            lines.append(f"- Xato: `{r.get('error_code')}` {r.get('error', '')[:200]}")
        lines.append("")

    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    bots = _load_bots(LIST_PATH)
    if not bots:
        raise SystemExit(f"Ro'yxat bo'sh: {LIST_PATH}")
    results = asyncio.run(probe_bots(bots, delay_sec=3.5, wait_sec=5.0))
    REPORT_JSON.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_analysis(results)
    ok = sum(1 for r in results if r.get("status") == "ok")
    print(f"\nYozildi: {REPORT_JSON}\n         {REPORT_MD}\nok={ok}/{len(results)}")


if __name__ == "__main__":
    main()
