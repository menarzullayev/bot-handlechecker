"""account.checkUsername — bitta username tekshiruvi."""

from __future__ import annotations

import importlib
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any


class MtprotoStatus(str, Enum):  # noqa: UP042 - str() output is kept
    AVAILABLE = "available"
    TAKEN = "taken"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class MtprotoResult:
    username: str
    status: MtprotoStatus
    available: bool | None
    slot: int
    latency_ms: float
    error: str | None = None
    error_code: str | None = None

    @property
    def is_available(self) -> bool:
        return self.status == MtprotoStatus.AVAILABLE


def _errors() -> Any:
    return importlib.import_module("pyrogram.errors")


async def check_username_mtproto(client: Any, username: str, *, slot: int) -> MtprotoResult:
    """Pyrogram Client orqali username mavjudligini tekshiradi."""
    started = time.perf_counter()
    errors = _errors()

    try:
        ok = await client.check_username("me", username)
        latency = (time.perf_counter() - started) * 1000
        if ok:
            return MtprotoResult(
                username=username,
                status=MtprotoStatus.AVAILABLE,
                available=True,
                slot=slot,
                latency_ms=latency,
            )
        return MtprotoResult(
            username=username,
            status=MtprotoStatus.TAKEN,
            available=False,
            slot=slot,
            latency_ms=latency,
        )
    except errors.FloodWait:
        raise
    except Exception as exc:
        latency = (time.perf_counter() - started) * 1000
        code = getattr(exc, "ID", type(exc).__name__)
        return MtprotoResult(
            username=username,
            status=MtprotoStatus.ERROR,
            available=None,
            slot=slot,
            latency_ms=latency,
            error=str(exc),
            error_code=str(code),
        )
