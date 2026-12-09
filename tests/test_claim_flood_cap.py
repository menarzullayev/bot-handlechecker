"""FloodWait cap of the claim scripts (flood.py): short waits repeat, long ones skip the account.

No real waiting happens: asyncio.sleep is replaced by a recorder, and the cap is a comparison of the
FloodWait value, so no clock is read (time-machine has nothing to control here).
"""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from handlechecker.modules.claim.application import claim, flood
from handlechecker.modules.claim.application.flood import AccountFloodedError, flood_retry


class FloodWaitError(Exception):
    def __init__(self, value: int) -> None:
        super().__init__(f"wait {value}")
        self.value = value


ERRORS = SimpleNamespace(FloodWait=FloodWaitError)


@pytest.fixture
def slept(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    waits: list[float] = []

    async def record(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(asyncio, "sleep", record)
    return waits


def _script(calls: list[Any]) -> Any:
    async def factory() -> Any:
        item = calls.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return factory


async def test_short_flood_wait_is_waited_out_and_repeated(slept: list[float]) -> None:
    result = await flood_retry(_script([FloodWaitError(20), "ok"]), "check", ERRORS)
    assert result == "ok"
    assert slept == [23]


async def test_wait_at_the_cap_is_still_waited_out(slept: list[float]) -> None:
    result = await flood_retry(
        _script([FloodWaitError(flood.MAX_FLOOD_WAIT), "ok"]), "check", ERRORS
    )
    assert result == "ok"
    assert slept == [flood.MAX_FLOOD_WAIT + 3]


async def test_wait_above_the_cap_skips_the_account_without_sleeping(slept: list[float]) -> None:
    with pytest.raises(AccountFloodedError, match="FloodWait 3600s"):
        await flood_retry(_script([FloodWaitError(3600)]), "create @x", ERRORS)
    assert slept == []


async def test_claim_username_raises_instead_of_waiting_long(
    monkeypatch: pytest.MonkeyPatch, slept: list[float]
) -> None:
    class Client:
        async def check_username(self, *_: Any) -> bool:
            raise FloodWaitError(7200)

    monkeypatch.setattr(
        claim,
        "_errors",
        lambda: SimpleNamespace(
            FloodWait=FloodWaitError,
            UsernamePurchaseAvailable=type("A", (Exception,), {}),
            UsernameInvalid=type("I", (Exception,), {}),
        ),
    )
    with pytest.raises(AccountFloodedError):
        await claim.claim_username(Client(), slot=1, username="abc")
    assert slept == []


async def test_run_claims_skips_the_flooded_account_and_keeps_the_others(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, slept: list[float]
) -> None:
    class Client:
        def __init__(self, slot: int) -> None:
            self.slot = slot

        async def start(self) -> None:
            return None

        async def stop(self) -> None:
            return None

        async def check_username(self, *_: Any) -> bool:
            if self.slot == 1:
                raise FloodWaitError(7200)  # slot 1 is in a long cooldown
            return True

        async def create_channel(self, title: str, description: str) -> Any:
            return SimpleNamespace(id=-100 - self.slot)

        async def set_chat_username(self, *_: Any) -> None:
            return None

    monkeypatch.setattr(
        claim,
        "_errors",
        lambda: SimpleNamespace(
            FloodWait=FloodWaitError,
            UsernamePurchaseAvailable=type("A", (Exception,), {}),
            UsernameInvalid=type("I", (Exception,), {}),
        ),
    )
    monkeypatch.setattr(claim, "load_sessions_with_slots", lambda: [(1, "s1"), (2, "s2")])
    monkeypatch.setattr(claim, "_make_client", lambda slot, session: Client(slot))

    results = await claim.run_claims(
        ["aaa1", "bbb2", "ccc3", "ddd4"], delay_sec=0, results_path=tmp_path / "r.jsonl"
    )

    by_name = {r.username: r for r in results}
    # round-robin: aaa1 and ccc3 go to slot 1 (flooded), bbb2 and ddd4 to slot 2
    assert by_name["aaa1"].status == "skipped_flood"
    assert by_name["ccc3"].status == "skipped_flood"
    assert by_name["bbb2"].status == "claimed"
    assert by_name["ddd4"].status == "claimed"
    assert slept == []


def _patch_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        claim,
        "_errors",
        lambda: SimpleNamespace(
            FloodWait=FloodWaitError,
            UsernamePurchaseAvailable=type("A", (Exception,), {}),
            UsernameInvalid=type("I", (Exception,), {}),
        ),
    )


async def test_short_check_flood_is_waited_out_then_checked_again(
    monkeypatch: pytest.MonkeyPatch, slept: list[float]
) -> None:
    _patch_errors(monkeypatch)

    class Client:
        def __init__(self) -> None:
            self.checks = 0

        async def check_username(self, *_: Any) -> bool:
            self.checks += 1
            if self.checks == 1:
                raise FloodWaitError(5)
            return True

        async def create_channel(self, *_: Any, **__: Any) -> SimpleNamespace:
            return SimpleNamespace(id=-100)

        async def set_chat_username(self, *_: Any) -> None:
            return None

    result = await claim.claim_username(Client(), slot=1, username="abc")
    assert result.status == "claimed"
    assert slept == [6]


async def test_short_create_flood_is_waited_out_then_created(
    monkeypatch: pytest.MonkeyPatch, slept: list[float]
) -> None:
    _patch_errors(monkeypatch)

    class Client:
        def __init__(self) -> None:
            self.creates = 0

        async def check_username(self, *_: Any) -> bool:
            return True

        async def create_channel(self, *_: Any, **__: Any) -> SimpleNamespace:
            self.creates += 1
            if self.creates == 1:
                raise FloodWaitError(5)
            return SimpleNamespace(id=-100)

        async def set_chat_username(self, *_: Any) -> None:
            return None

    result = await claim.claim_username(Client(), slot=1, username="abc")
    assert result.status == "claimed"
    assert slept == [6]


async def test_long_create_flood_skips_the_account_without_waiting(
    monkeypatch: pytest.MonkeyPatch, slept: list[float]
) -> None:
    _patch_errors(monkeypatch)

    class Client:
        async def check_username(self, *_: Any) -> bool:
            return True

        async def create_channel(self, *_: Any, **__: Any) -> SimpleNamespace:
            raise FloodWaitError(7200)

    with pytest.raises(AccountFloodedError):
        await claim.claim_username(Client(), slot=1, username="abc")
    assert slept == []
