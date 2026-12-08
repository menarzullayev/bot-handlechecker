"""Sentry error reporting for the CLI tools: ERROR logs only, tokens and personal data removed.

Off unless SENTRY_DSN is set. Heartbeats for the long-running monitors live in the shell scripts
(scripts/monitors/lib/heartbeat.sh), because those processes are shell watchdogs.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Mapping
from typing import Any, cast

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.types import Event, Hint

TOKEN_RE = re.compile(r"\d{6,}:[A-Za-z0-9_-]{30,}")
PERSONAL_KEYS = ("user", "request", "breadcrumbs")


def scrub(event: Event, hint: Hint) -> Event | None:
    """Drop personal keys and replace bot tokens everywhere in the event."""
    data: dict[str, Any] = dict(event)
    for key in PERSONAL_KEYS:
        data.pop(key, None)
    cleaned = TOKEN_RE.sub("<redacted>", json.dumps(data, ensure_ascii=False, default=str))
    return cast(Event, json.loads(cleaned))


def init(env: Mapping[str, str] | None = None) -> bool:
    dsn = (env if env is not None else os.environ).get("SENTRY_DSN")
    if not dsn:
        return False
    sentry_sdk.init(
        dsn=dsn,
        integrations=[LoggingIntegration(level=logging.INFO, event_level=logging.ERROR)],
        before_send=scrub,
        traces_sample_rate=0.0,
    )
    return True
