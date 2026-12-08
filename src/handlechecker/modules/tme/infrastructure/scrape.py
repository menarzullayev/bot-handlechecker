"""t.me/{username} HTML scrape."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from enum import StrEnum
from html import unescape

from handlechecker.shared.infrastructure.http import HTTP_ERRORS, AsyncClient

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
TME_URL = "https://t.me/{username}"

_OG_TITLE_RE = re.compile(r'property="og:title" content="([^"]*)"', re.IGNORECASE)
_PAGE_TITLE_RE = re.compile(
    r'class="tgme_page_title"[^>]*>\s*<span[^>]*dir="auto">([^<]+)',
    re.IGNORECASE,
)
_PAGE_EXTRA_RE = re.compile(r'class="tgme_page_extra"[^>]*>([^<]+)', re.IGNORECASE)
_TITLE_TAG_RE = re.compile(r"<title>([^<]+)</title>", re.IGNORECASE)


class TmeStatus(StrEnum):
    TAKEN = "taken"
    MAYBE_FREE = "maybe_free"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class TmeResult:
    username: str
    status: TmeStatus
    og_title: str | None = None
    page_title: str | None = None
    page_extra: str | None = None
    http_status: int | None = None
    error: str | None = None

    @property
    def is_maybe_free(self) -> bool:
        return self.status == TmeStatus.MAYBE_FREE

    @property
    def should_filter(self) -> bool:
        return self.status == TmeStatus.TAKEN


def classify_tme_html(username: str, html: str, *, http_status: int = 200) -> TmeResult:
    """t.me HTML dan band / maybe_free ajratadi."""
    if http_status >= 400:
        return TmeResult(
            username=username,
            status=TmeStatus.ERROR,
            http_status=http_status,
            error=f"http_{http_status}",
        )

    og_m = _OG_TITLE_RE.search(html)
    og_title = unescape(og_m.group(1).strip()) if og_m else None
    page_m = _PAGE_TITLE_RE.search(html)
    page_title = unescape(page_m.group(1).strip()) if page_m else None
    extra_m = _PAGE_EXTRA_RE.search(html)
    page_extra = unescape(extra_m.group(1).strip()) if extra_m else None
    title_m = _TITLE_TAG_RE.search(html)
    title_tag = unescape(title_m.group(1).strip()) if title_m else None

    generic_og = og_title == f"Telegram: Contact @{username}"

    if page_title:
        return TmeResult(
            username=username,
            status=TmeStatus.TAKEN,
            og_title=og_title,
            page_title=page_title,
            page_extra=page_extra,
            http_status=http_status,
        )

    if page_extra:
        low = page_extra.lower()
        if "subscriber" in low or "member" in low:
            return TmeResult(
                username=username,
                status=TmeStatus.TAKEN,
                og_title=og_title,
                page_title=page_title,
                page_extra=page_extra,
                http_status=http_status,
            )

    if title_tag:
        if title_tag.startswith("Telegram: Launch @"):
            return TmeResult(
                username=username,
                status=TmeStatus.TAKEN,
                og_title=og_title,
                page_title=page_title,
                page_extra=page_extra,
                http_status=http_status,
            )
        if title_tag.startswith("Telegram: View @") and page_extra:
            return TmeResult(
                username=username,
                status=TmeStatus.TAKEN,
                og_title=og_title,
                page_title=page_title,
                page_extra=page_extra,
                http_status=http_status,
            )

    if og_title and not generic_og and not og_title.startswith("Telegram: Contact @"):
        return TmeResult(
            username=username,
            status=TmeStatus.TAKEN,
            og_title=og_title,
            page_title=page_title,
            page_extra=page_extra,
            http_status=http_status,
        )

    if generic_og:
        return TmeResult(
            username=username,
            status=TmeStatus.MAYBE_FREE,
            og_title=og_title,
            page_title=page_title,
            page_extra=page_extra,
            http_status=http_status,
        )

    return TmeResult(
        username=username,
        status=TmeStatus.MAYBE_FREE,
        og_title=og_title,
        page_title=page_title,
        page_extra=page_extra,
        http_status=http_status,
    )


async def fetch_tme_status(
    client: AsyncClient,
    username: str,
    *,
    retries: int = 3,
) -> TmeResult:
    url = TME_URL.format(username=username)
    last: TmeResult | None = None
    for attempt in range(retries):
        try:
            resp = await client.get(url)
            result = classify_tme_html(username, resp.text, http_status=resp.status_code)
            if result.status != TmeStatus.ERROR or attempt == retries - 1:
                return result
            last = result
        except HTTP_ERRORS as exc:
            last = TmeResult(
                username=username,
                status=TmeStatus.ERROR,
                error=type(exc).__name__,
            )
            if attempt == retries - 1:
                return last
        await asyncio.sleep(0.3 * (attempt + 1))
    return last or TmeResult(username=username, status=TmeStatus.ERROR, error="unknown")
