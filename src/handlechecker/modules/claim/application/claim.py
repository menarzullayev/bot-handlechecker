"""Bo'sh username uchun kanal yaratish va @username egallash."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import importlib
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from handlechecker.modules.claim.application.flood import (
    MAX_FLOOD_WAIT,
    AccountFloodedError,
    flood_wait_value,
)
from handlechecker.modules.telegram.infrastructure.session_store import load_sessions_with_slots
from handlechecker.modules.words.infrastructure.fetch import DEFAULT_DATA_DIR
from handlechecker.shared.infrastructure.config import get_settings

RESULTS_PATH = DEFAULT_DATA_DIR / "processed" / "claim_channels.jsonl"


def _pyrogram() -> Any:
    return importlib.import_module("pyrogram")


def _errors() -> Any:
    return importlib.import_module("pyrogram.errors")


def _make_client(slot: int, session_string: str) -> Any:
    settings = get_settings()
    if not settings.telegram_configured:
        raise RuntimeError("TELEGRAM_API_ID / TELEGRAM_API_HASH .env da sozlang")
    pyrogram = _pyrogram()
    return pyrogram.Client(
        name=f"hc_claim_{slot}",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
        session_string=session_string,
        in_memory=True,
    )


@dataclass
class ClaimResult:
    username: str
    slot: int
    status: str  # claimed | skipped_taken | skipped_flood | error
    channel_id: int | None = None
    channel_title: str | None = None
    error: str | None = None
    error_code: str | None = None


def _channel_title(username: str) -> str:
    return username.replace("_", " ").title()


async def _check_available(client: Any, username: str) -> tuple[bool, str | None, str | None]:
    """(available, status_hint, error_code)"""
    errors = _errors()
    try:
        ok = await client.check_username("me", username)
        if ok:
            return True, None, None
        return False, "skipped_taken", None
    except errors.UsernamePurchaseAvailable:
        return False, "fragment_purchase", "USERNAME_PURCHASE_AVAILABLE"
    except errors.UsernameInvalid:
        return False, "invalid_username", "USERNAME_INVALID"
    except errors.FloodWait as exc:
        wait = flood_wait_value(exc)
        if wait > MAX_FLOOD_WAIT:
            raise AccountFloodedError(f"check @{username}: FloodWait {wait}s") from exc
        await asyncio.sleep(wait + 1)
        return await _check_available(client, username)
    except Exception as exc:
        code = getattr(exc, "ID", type(exc).__name__)
        return False, "error", str(code)


async def claim_username(
    client: Any,
    *,
    slot: int,
    username: str,
    dry_run: bool = False,
) -> ClaimResult:
    errors = _errors()
    username = username.lstrip("@").lower()

    available, hint, code = await _check_available(client, username)
    if not available:
        return ClaimResult(
            username=username,
            slot=slot,
            status=hint or "skipped_taken",
            error_code=code,
        )

    if dry_run:
        return ClaimResult(username=username, slot=slot, status="available_dry_run")

    title = _channel_title(username)
    for _attempt in range(3):
        try:
            chat = await client.create_channel(title, description=f"@{username}")
            channel_id = int(chat.id)
            await client.set_chat_username(channel_id, username)
            return ClaimResult(
                username=username,
                slot=slot,
                status="claimed",
                channel_id=channel_id,
                channel_title=title,
            )
        except errors.FloodWait as exc:
            wait = flood_wait_value(exc)
            if wait > MAX_FLOOD_WAIT:
                raise AccountFloodedError(f"create @{username}: FloodWait {wait}s") from exc
            await asyncio.sleep(wait + 1)
        except Exception as exc:
            err_code = getattr(exc, "ID", type(exc).__name__)
            return ClaimResult(
                username=username,
                slot=slot,
                status="error",
                error=str(exc),
                error_code=str(err_code),
            )
    return ClaimResult(username=username, slot=slot, status="error", error="max retries")


async def run_claims(
    usernames: list[str],
    *,
    delay_sec: float = 2.5,
    dry_run: bool = False,
    results_path: Path = RESULTS_PATH,
) -> list[ClaimResult]:
    sessions = load_sessions_with_slots()
    if not sessions:
        raise RuntimeError("Hech qanday HC_SESSION_* topilmadi")

    results_path.parent.mkdir(parents=True, exist_ok=True)
    clients: dict[int, Any] = {}
    started: dict[int, bool] = {}
    flooded: set[int] = set()  # accounts skipped for the rest of this run (flood.py)

    async def get_client(slot: int, session: str) -> Any:
        if slot not in clients:
            clients[slot] = _make_client(slot, session)
        client = clients[slot]
        if not started.get(slot):
            await client.start()
            started[slot] = True
        return client

    already_claimed: set[str] = set()
    if results_path.is_file():  # noqa: ASYNC240 - ASYNC240 one-shot operator script; blocking read is intended
        for line in results_path.read_text(encoding="utf-8").splitlines():  # noqa: ASYNC240
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("status") == "claimed":
                already_claimed.add(row["username"])

    out: list[ClaimResult] = []
    try:
        for i, raw in enumerate(usernames):
            username = raw.lstrip("@").lower().strip()
            if not username or username in already_claimed:
                if username in already_claimed:
                    print(f"[skip] @{username} allaqachon egallangan")
                continue
            slot, session = sessions[i % len(sessions)]
            if slot in flooded:
                result = ClaimResult(username=username, slot=slot, status="skipped_flood")
            else:
                client = await get_client(slot, session)
                try:
                    result = await claim_username(
                        client, slot=slot, username=username, dry_run=dry_run
                    )
                except AccountFloodedError as exc:
                    flooded.add(slot)
                    print(f"[flood] slot={slot}: {exc}; akkaunt bu safar o'tkazib yuboriladi")
                    result = ClaimResult(username=username, slot=slot, status="skipped_flood")
            out.append(result)
            with results_path.open("a", encoding="utf-8") as f:
                row = asdict(result)
                row["ts"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(
                f"[{i + 1}/{len(usernames)}] slot={slot} @{username} -> {result.status}"
                + (f" id={result.channel_id}" if result.channel_id else "")
                + (f" ({result.error_code})" if result.error else "")
            )
            if delay_sec > 0 and i + 1 < len(usernames):
                await asyncio.sleep(delay_sec)
    finally:
        for slot, client in clients.items():
            if started.get(slot):
                with contextlib.suppress(Exception):
                    await client.stop()

    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Bo'sh username uchun kanal ochish")
    parser.add_argument("usernames", nargs="*", help="@username ro'yxati")
    parser.add_argument("--file", type=Path, help="Har qatorda bitta username")
    parser.add_argument("--delay", type=float, default=2.5)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    names: list[str] = list(args.usernames)
    if args.file:
        names.extend(
            line.strip().lstrip("@")
            for line in args.file.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        )
    if not names:
        raise SystemExit("Username berilmadi")

    results = asyncio.run(run_claims(names, delay_sec=args.delay, dry_run=args.dry_run))
    claimed = sum(1 for r in results if r.status == "claimed")
    taken = sum(1 for r in results if r.status == "skipped_taken")
    errors = sum(1 for r in results if r.status == "error")
    print(f"\nJami: {len(results)} | claimed={claimed} taken={taken} errors={errors}")


if __name__ == "__main__":
    main()
