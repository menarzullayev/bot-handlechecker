"""The claim scripts main() flows with a flooded account (flood.py): the flooded account is skipped
for the rest of the run, the other accounts keep going. Real Telegram is replaced by a fake
pyrogram; FloodWait waits are replaced by a recorder, so nothing really waits."""

import asyncio
import importlib
from types import SimpleNamespace
from typing import Any

import pytest

from handlechecker.modules.claim.application import claim_5, claim_distributed, claim_resume


class FakeFloodWaitError(Exception):
    def __init__(self, value: int) -> None:
        super().__init__(f"wait {value}")
        self.value = value


FAKE_ERRORS = SimpleNamespace(FloodWait=FakeFloodWaitError)


class FakeClient:
    def __init__(self, session: str, floods: dict[str, int]) -> None:
        self.session = session
        self.floods = floods

    async def __aenter__(self) -> FakeClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def get_me(self) -> SimpleNamespace:
        return SimpleNamespace(username=f"acct_{self.session}", id=1)

    def _flood(self) -> None:
        if self.session in self.floods:
            raise FakeFloodWaitError(self.floods[self.session])

    async def check_username(self, *_: Any) -> bool:
        self._flood()
        return True

    async def create_channel(self, *_: Any, **__: Any) -> SimpleNamespace:
        self._flood()
        return SimpleNamespace(id=-100)

    async def set_chat_username(self, *_: Any) -> None:
        return None

    async def send_message(self, *_: Any) -> SimpleNamespace:
        return SimpleNamespace(id=1)

    async def pin_chat_message(self, *_: Any, **__: Any) -> None:
        return None


class FakePyrogram:
    def __init__(self, floods: dict[str, int]) -> None:
        self.floods = floods

    def Client(self, **kwargs: Any) -> FakeClient:  # noqa: N802 - pyrogram's own name
        return FakeClient(kwargs["session_string"], self.floods)


@pytest.fixture
def scripts(monkeypatch: pytest.MonkeyPatch) -> None:
    """No real waits; every script reads the same two sessions and the same settings."""

    async def no_wait(_seconds: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", no_wait)
    for module in (claim_distributed, claim_resume, claim_5):
        monkeypatch.setattr(
            module,
            "get_settings",
            lambda: SimpleNamespace(telegram_api_id=1, telegram_api_hash="h"),
        )
        monkeypatch.setattr(
            module, "load_sessions_with_slots", lambda: [(1, "s1"), (2, "s2"), (5, "s5")]
        )


def _fake_import(monkeypatch: pytest.MonkeyPatch, floods: dict[str, int]) -> None:
    real_import = importlib.import_module

    def fake(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "pyrogram":
            return FakePyrogram(floods)
        if name == "pyrogram.errors":
            return FAKE_ERRORS
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(importlib, "import_module", fake)


async def test_distributed_flooded_account_skips_its_remaining_usernames(
    monkeypatch: pytest.MonkeyPatch, scripts: None, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(claim_distributed, "ASSIGN", {1: ["aaa", "bbb"], 2: ["ccc"]})
    _fake_import(monkeypatch, {"s1": 7200})

    await claim_distributed.main()

    out = capsys.readouterr().out
    assert "slot 1: " in out
    assert "o'tkazib yuboriladi" in out
    assert "✅ @bbb" not in out  # skipped with the account
    assert "✅ @ccc" in out  # the other account goes on


async def test_resume_flooded_account_stops_the_remaining_usernames(
    monkeypatch: pytest.MonkeyPatch, scripts: None, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(claim_resume, "REMAINING", ["u1", "u2", "u3"])
    _fake_import(monkeypatch, {"s5": 7200})

    await claim_resume.main()

    out = capsys.readouterr().out
    assert "o'tkazib yuboriladi" in out
    assert "EGALLANDI (0/6)" in out  # the flooded account claims nothing more
    assert "@u3" in out  # listed as left over


async def test_claim5_flooded_account_fails_only_its_own_username(
    monkeypatch: pytest.MonkeyPatch, scripts: None, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(claim_5, "ASSIGN", [(1, "aaa"), (2, "bbb")])
    _fake_import(monkeypatch, {"s1": 7200})

    await claim_5.main()

    out = capsys.readouterr().out
    assert "@aaa" in out  # its own account failed
    assert "✅ slot 2 @acct_s2: @bbb" in out  # the next account claims
