"""Telegram userbot login — QR va telefon."""

from __future__ import annotations

import contextlib
import getpass
import importlib
from typing import Any

from handlechecker.modules.telegram.infrastructure.session_store import resolve_slot, save_session
from handlechecker.shared.infrastructure.config import get_settings


def _pyrogram() -> Any:
    try:
        return importlib.import_module("pyrogram")
    except ImportError as exc:
        raise RuntimeError("kurigram/pyrogram o'rnatilmagan: pip install -e '.[telegram]'") from exc


def _errors() -> Any:
    return importlib.import_module("pyrogram.errors")


def _make_client(name: str) -> Any:
    settings = get_settings()
    if not settings.telegram_configured:
        raise RuntimeError("TELEGRAM_API_ID / TELEGRAM_API_HASH .env da sozlang")
    pyrogram = _pyrogram()
    return pyrogram.Client(
        name=name,
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        in_memory=True,
    )


def _print_qr(url: str) -> None:
    print(f"\nQR URL: {url}\n")
    try:
        import qrcode  # type: ignore[import-untyped]

        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
        print()
    except ImportError:
        print(
            "Terminal QR uchun: pip install qrcode\n"
            "Yoki telefonda: Settings → Devices → Link Desktop Device → URL ni skanerlang\n"
        )


async def login_qr(*, slot: int | None = None, password: str | None = None) -> dict[str, Any]:
    """QR kod bilan login."""
    chosen = resolve_slot(slot)
    _pyrogram()  # import check: fails early with a clear error
    errors = _errors()
    client = _make_client(f"hc_auth_qr_{chosen}")

    print(
        f"📷 QR login\n   Telegram → Settings → Devices → Link Desktop Device\n   Slot: {chosen}\n"
    )

    await client.connect()
    try:
        qr_mod = importlib.import_module("pyrogram.qrlogin")
        qr_login = qr_mod.QRLogin(client, [])
        await qr_login.recreate()
        _print_qr(qr_login.url)

        me = None
        while me is None:
            try:
                signed = await qr_login.wait(timeout=30)
                if signed:
                    me = signed
                    break
            except TimeoutError:
                print("QR yangilanmoqda...")
                await qr_login.recreate()
                _print_qr(qr_login.url)
            except errors.AuthTokenExpired:
                print("QR muddati tugadi, yangilanmoqda...")
                await qr_login.recreate()
                _print_qr(qr_login.url)
            except errors.SessionPasswordNeeded:
                hint = ""
                with contextlib.suppress(Exception):
                    hint = await client.get_password_hint()
                if hint:
                    print(f"2FA hint: {hint}")
                pwd = password or getpass.getpass("2FA parol: ")
                me = await client.check_password(pwd)

        session_string: str = await client.export_session_string()
        phone = getattr(me, "phone_number", None)
        path = save_session(
            chosen,
            session_string,
            telegram_id=int(me.id),
            phone=str(phone) if phone else None,
            username=getattr(me, "username", None),
            first_name=getattr(me, "first_name", None),
            is_premium=bool(getattr(me, "is_premium", False)),
            method="qr",
        )
        return {
            "slot": chosen,
            "telegram_id": int(me.id),
            "first_name": getattr(me, "first_name", None),
            "username": getattr(me, "username", None),
            "phone": phone,
            "session_file": str(path),
        }
    finally:
        with contextlib.suppress(Exception):
            await client.disconnect()


async def login_phone(
    *,
    phone: str | None = None,
    slot: int | None = None,
    password: str | None = None,
) -> dict[str, Any]:
    """Telefon + kod (+ 2FA) bilan login."""
    chosen = resolve_slot(slot)
    errors = _errors()
    client = _make_client(f"hc_auth_phone_{chosen}")

    if not phone:
        phone = input("Telefon (+998...): ").strip()  # noqa: ASYNC250 - interactive login
    if not phone:
        raise RuntimeError("Telefon raqam kiritilmadi")

    print(f"📲 Kod yuborilmoqda: {phone} (slot {chosen})")
    await client.connect()
    try:
        sent = await client.send_code(phone)
        code = input("Telegram kodini kiriting: ").strip()  # noqa: ASYNC250 - interactive login
        if not code:
            raise RuntimeError("Kod kiritilmadi")

        try:
            await client.sign_in(phone, sent.phone_code_hash, code)
        except errors.SessionPasswordNeeded:
            hint = ""
            with contextlib.suppress(Exception):
                hint = await client.get_password_hint()
            if hint:
                print(f"2FA hint: {hint}")
            pwd = password or getpass.getpass("2FA parol: ")
            await client.check_password(pwd)

        me = await client.get_me()
        session_string: str = await client.export_session_string()
        path = save_session(
            chosen,
            session_string,
            telegram_id=int(me.id),
            phone=phone,
            username=getattr(me, "username", None),
            first_name=getattr(me, "first_name", None),
            is_premium=bool(getattr(me, "is_premium", False)),
            method="phone",
        )
        return {
            "slot": chosen,
            "telegram_id": int(me.id),
            "first_name": getattr(me, "first_name", None),
            "username": getattr(me, "username", None),
            "phone": phone,
            "session_file": str(path),
        }
    finally:
        with contextlib.suppress(Exception):
            await client.disconnect()
