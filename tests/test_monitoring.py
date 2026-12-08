"""Error reporting is off without SENTRY_DSN; events lose tokens and personal data."""

from typing import Any, cast

import pytest
import sentry_sdk
from sentry_sdk.types import Event

from handlechecker.shared.infrastructure import monitoring

SAMPLE = "123456789:" + "AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"


def test_init_is_off_without_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: called.append("init"))
    assert monitoring.init({}) is False
    assert called == []


def test_init_with_dsn_registers_scrub(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: seen.update(kw))
    assert monitoring.init({"SENTRY_DSN": "https://k@o.ingest.sentry.io/1"}) is True
    assert seen["before_send"] is monitoring.scrub


def test_scrub_removes_personal_keys_and_redacts_tokens() -> None:
    event = {"message": f"bad token {SAMPLE}", "user": {"id": 1}, "request": {}, "breadcrumbs": []}
    out = monitoring.scrub(cast(Event, event), {})
    assert out is not None
    assert "user" not in out
    assert "request" not in out
    assert SAMPLE not in str(out)
    assert out["message"] == "bad token <redacted>"


def test_scrub_keeps_plain_text() -> None:
    assert monitoring.scrub(cast(Event, {"message": "ok 12345"}), {}) == {"message": "ok 12345"}
