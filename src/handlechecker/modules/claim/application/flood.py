"""FloodWait handling for the claim scripts.

A FloodWait of at most MAX_FLOOD_WAIT seconds is waited out and the same call repeated. A longer one
raises AccountFloodedError: the caller skips that account for the rest of the run, and its usernames
stay unclaimed so a later run retries them. Waiting longer would block every other account of a
sequential run.

MAX_FLOOD_WAIT = 300 s: per-action floods of account creation and username changes last seconds to a
few minutes; a wait beyond five minutes is an account cooldown, which the next run should wait out.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import structlog

log = structlog.get_logger(__name__)
MAX_FLOOD_WAIT = 300


class AccountFloodedError(Exception):
    """A FloodWait longer than MAX_FLOOD_WAIT: the account is skipped for the rest of the run."""


def flood_wait_value(exc: BaseException) -> int:
    """Seconds of a FloodWait (pyrogram `value`, typed Optional; 30 when missing)."""
    return int(getattr(exc, "value", 30) or 30)


async def flood_retry(factory: Callable[[], Awaitable[Any]], label: str, errors: Any) -> Any:
    while True:
        try:
            return await factory()
        except errors.FloodWait as e:
            wait = flood_wait_value(e)
            if wait > MAX_FLOOD_WAIT:
                raise AccountFloodedError(f"{label}: FloodWait {wait}s > {MAX_FLOOD_WAIT}s") from e
            log.warning("flood_wait_short", label=label, wait=wait)
            await asyncio.sleep(wait + 3)
