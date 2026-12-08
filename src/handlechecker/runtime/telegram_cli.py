"""Telegram MTProto CLI."""

from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from handlechecker.modules.telegram.infrastructure.auth import login_phone, login_qr
from handlechecker.modules.telegram.infrastructure.session_store import list_sessions
from handlechecker.shared.infrastructure.config import get_settings


def config_main() -> None:
    s = get_settings()
    print(f"TELEGRAM_API_ID:  {s.telegram_api_id or "(yo'q)"}")
    print(
        f"TELEGRAM_API_HASH: {'*' * 8 + s.telegram_api_hash[-4:] if s.telegram_api_hash else "(yo'q)"}"  # noqa: E501 - console status line
    )
    print(f"telegram_configured: {s.telegram_configured}")
    sessions = s.session_strings()
    print(f"sessions: {len(sessions)}")


def _print_saved(result: dict[str, Any]) -> None:
    print("\n✅ Session saqlandi")
    print(f"   Slot:       {result['slot']}")
    print(f"   User:       {result.get('first_name')} (id={result['telegram_id']})")
    if result.get("username"):
        print(f"   Username:   @{result['username']}")
    if result.get("phone"):
        print(f"   Phone:      {result['phone']}")
    print(f"   Fayl:       {result['session_file']}")
    print(f"   .env:       HC_SESSION_{result['slot']} yangilandi\n")


def auth_main() -> None:
    parser = argparse.ArgumentParser(description="Telegram userbot session login")
    sub = parser.add_subparsers(dest="command", required=True)

    p_qr = sub.add_parser("qr", help="QR kod bilan login")
    p_qr.add_argument("--slot", type=int, default=None, help="slot N (default: keyingi bo'sh)")
    p_qr.add_argument("--password", default=None, help="2FA parol (ixtiyoriy)")

    p_phone = sub.add_parser("phone", help="Telefon + kod (+ 2FA)")
    p_phone.add_argument("--phone", default=None, help="+998...")
    p_phone.add_argument("--slot", type=int, default=None, help="slot N (default: keyingi bo'sh)")
    p_phone.add_argument("--password", default=None, help="2FA parol (ixtiyoriy)")

    sub.add_parser("list", help="Mavjud sessionlar")
    sub.add_parser("config", help="API sozlamalarini ko'rish")

    args = parser.parse_args()

    if args.command == "config":
        config_main()
        return

    if args.command == "list":
        rows = list_sessions()
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    if args.command == "qr":
        result = asyncio.run(login_qr(slot=args.slot, password=args.password))
        _print_saved(result)
        return

    if args.command == "phone":
        result = asyncio.run(login_phone(phone=args.phone, slot=args.slot, password=args.password))
        _print_saved(result)
        return


def main() -> None:
    auth_main()
