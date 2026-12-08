"""Fragment.com searchAuctions API orqali username holati."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass, field
from enum import StrEnum
from html import unescape
from typing import Any

import aiohttp

from handlechecker.shared.infrastructure.http import HTTP_ERRORS, AsyncClient

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
FRAGMENT_BASE_URL = "https://fragment.com"
# connect/read/pool alohida — osilib qolgan keepalive ulanishlarni kesadi
FRAGMENT_HTTP_TIMEOUT = aiohttp.ClientTimeout(
    total=None, connect=10.0, sock_connect=8.0, sock_read=15.0
)
REQUEST_TIMEOUT = FRAGMENT_HTTP_TIMEOUT  # eski nom
WORKER_TIMEOUT_SEC = 30.0

_API_HASH_RE = re.compile(r'apiUrl":"\\/api\?hash=([a-f0-9]+)"')
_ROW_RE = re.compile(r'<tr class="tm-row-selectable[^"]*">(.*?)</tr>', re.DOTALL | re.IGNORECASE)
_SUBDOMAIN_RE = re.compile(r'class="subdomain">([^<]+)<', re.IGNORECASE)
_THIN_STATUS_RE = re.compile(
    r'class="table-cell-status-thin[^"]*"[^>]*>([^<]+)',
    re.IGNORECASE,
)
_WIDE_STATUS_RE = re.compile(
    r'class="table-cell-value tm-value tm-status-[^"]*"[^>]*>([^<]+)',
    re.IGNORECASE,
)
_MIN_BID_RE = re.compile(
    r'icon-before icon-ton">([\d.,]+)',
    re.IGNORECASE,
)
_USERNAME_STATUS_RE = re.compile(
    r'class="tm-section-header-status[^"]*"[^>]*>([^<]+)',
    re.IGNORECASE,
)

# Fragment'da ro'yxatda — bepul egallab bo'lmaydi yoki allaqachon band.
FILTERED_STATUSES = frozenset({"available", "taken", "sold", "on_auction", "for_sale"})


class FragmentStatus(StrEnum):
    UNLISTED = "unlisted"
    AVAILABLE = "available"
    TAKEN = "taken"
    SOLD = "sold"
    ON_AUCTION = "on_auction"
    FOR_SALE = "for_sale"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class FragmentResult:
    username: str
    status: FragmentStatus
    min_bid_ton: str | None = None
    raw_status: str | None = None
    http_status: int | None = None
    error: str | None = None

    @property
    def is_unlisted(self) -> bool:
        return self.status == FragmentStatus.UNLISTED

    @property
    def should_filter(self) -> bool:
        return self.status.value in FILTERED_STATUSES


@dataclass
class FragmentApiSession:
    api_url: str
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


def _normalize_status_label(label: str) -> FragmentStatus:
    key = label.strip().lower().replace(" ", "_")
    mapping = {
        "available": FragmentStatus.AVAILABLE,
        "unavailable": FragmentStatus.UNLISTED,
        "taken": FragmentStatus.TAKEN,
        "sold": FragmentStatus.SOLD,
        "on_auction": FragmentStatus.ON_AUCTION,
        "for_sale": FragmentStatus.FOR_SALE,
        "resale": FragmentStatus.FOR_SALE,
    }
    return mapping.get(key, FragmentStatus.ERROR)


def _row_for_username(html: str, username: str) -> str | None:
    want = username.lower()
    for row in _ROW_RE.findall(html):
        subdomain_m = _SUBDOMAIN_RE.search(row)
        if subdomain_m and subdomain_m.group(1).lower() == want:
            return str(row)
    return None


def _status_label_from_row(row: str) -> str | None:
    thin_m = _THIN_STATUS_RE.search(row)
    if thin_m:
        return unescape(thin_m.group(1).strip())
    wide_m = _WIDE_STATUS_RE.search(row)
    if wide_m:
        return unescape(wide_m.group(1).strip())
    return None


def classify_fragment_search_html(
    username: str, html: str, *, http_status: int = 200
) -> FragmentResult:
    """searchAuctions javobidagi HTML dan username holatini aniqlaydi."""
    if http_status >= 400:
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=http_status,
            error=f"http_{http_status}",
        )

    row = _row_for_username(html, username)
    if row is None:
        return FragmentResult(
            username=username, status=FragmentStatus.UNLISTED, http_status=http_status
        )

    if "tm-status-unavail" in row or "js-auction-unavail" in row:
        raw = _status_label_from_row(row)
        if raw:
            status = _normalize_status_label(raw)
            if status != FragmentStatus.ERROR:
                bid_m = _MIN_BID_RE.search(row)
                return FragmentResult(
                    username=username,
                    status=status,
                    min_bid_ton=bid_m.group(1) if bid_m else None,
                    raw_status=raw,
                    http_status=http_status,
                )
        return FragmentResult(
            username=username,
            status=FragmentStatus.UNLISTED,
            raw_status=raw,
            http_status=http_status,
        )

    raw = _status_label_from_row(row)
    if not raw:
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=http_status,
            error="status_not_found",
        )

    status = _normalize_status_label(raw)
    bid_m = _MIN_BID_RE.search(row)
    min_bid = bid_m.group(1) if bid_m else None

    return FragmentResult(
        username=username,
        status=status,
        min_bid_ton=min_bid,
        raw_status=raw,
        http_status=http_status,
    )


def classify_fragment_username_html(
    username: str, html: str, *, http_status: int = 200
) -> FragmentResult:
    """GET /username/{name} javobidagi HTML dan holatni aniqlaydi."""
    if http_status >= 400:
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=http_status,
            error=f"http_{http_status}",
        )

    status_m = _USERNAME_STATUS_RE.search(html)
    if not status_m:
        return FragmentResult(
            username=username,
            status=FragmentStatus.UNLISTED,
            http_status=http_status,
        )

    raw = unescape(status_m.group(1).strip())
    status = _normalize_status_label(raw)
    if status == FragmentStatus.ERROR:
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            raw_status=raw,
            http_status=http_status,
            error="status_not_found",
        )

    bid_m = _MIN_BID_RE.search(html)
    return FragmentResult(
        username=username,
        status=status,
        min_bid_ton=bid_m.group(1) if bid_m else None,
        raw_status=raw,
        http_status=http_status,
    )


async def bootstrap_fragment_session(client: AsyncClient) -> FragmentApiSession:
    """Cookie va API hash olish uchun bosh sahifani yuklaydi."""
    resp = await client.get(f"{FRAGMENT_BASE_URL}/")
    resp.raise_for_status()
    match = _API_HASH_RE.search(resp.text)
    if not match:
        raise RuntimeError("Fragment API hash topilmadi")
    return FragmentApiSession(api_url=f"{FRAGMENT_BASE_URL}/api?hash={match.group(1)}")


async def _refresh_session(client: AsyncClient, session: FragmentApiSession) -> None:
    fresh = await bootstrap_fragment_session(client)
    async with session.lock:
        session.api_url = fresh.api_url


async def _search_once(
    client: AsyncClient,
    session: FragmentApiSession,
    username: str,
) -> FragmentResult:
    async with session.lock:
        api_url = session.api_url
    resp = await client.post(
        api_url,
        data={
            "method": "searchAuctions",
            "type": "usernames",
            "query": username,
            "filter": "",
            "sort": "",
        },
    )

    try:
        payload: dict[str, Any] | list[Any] = resp.json()
    except ValueError:
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=resp.status_code,
            error="invalid_json",
        )

    if isinstance(payload, list):
        return await _username_page_once(client, username)

    if not isinstance(payload, dict):
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=resp.status_code,
            error=f"unexpected_payload_{type(payload).__name__}",
        )

    if not payload.get("ok"):
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=resp.status_code,
            error=str(payload.get("error") or "api_error"),
        )

    return classify_fragment_search_html(
        username,
        str(payload.get("html") or ""),
        http_status=resp.status_code,
    )


async def _username_page_once(client: AsyncClient, username: str) -> FragmentResult:
    resp = await client.get(
        f"{FRAGMENT_BASE_URL}/username/{username}",
        headers={
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "X-Requested-With": "XMLHttpRequest",
            "X-AJ-Referer": f"{FRAGMENT_BASE_URL}/?query=%40{username}",
        },
    )

    try:
        payload: dict[str, Any] = resp.json()
    except ValueError:
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=resp.status_code,
            error="invalid_json",
        )

    if not isinstance(payload, dict):
        return FragmentResult(
            username=username,
            status=FragmentStatus.ERROR,
            http_status=resp.status_code,
            error=f"unexpected_payload_{type(payload).__name__}",
        )

    if "h" not in payload:
        return FragmentResult(
            username=username, status=FragmentStatus.UNLISTED, http_status=resp.status_code
        )

    return classify_fragment_username_html(
        username,
        str(payload.get("h") or ""),
        http_status=resp.status_code,
    )


async def fetch_fragment_status(
    client: AsyncClient,
    username: str,
    *,
    session: FragmentApiSession,
    retries: int = 3,
) -> FragmentResult:
    """Fragment searchAuctions API orqali username holatini tekshiradi."""
    last: FragmentResult | None = None
    for attempt in range(retries):
        try:
            result = await _search_once(client, session, username)
            if result.status != FragmentStatus.ERROR:
                return result
            if result.error in {"Bad request", "Invalid type"} and attempt < retries - 1:
                await _refresh_session(client, session)
                await asyncio.sleep(0.5 * (attempt + 1))
                last = result
                continue
            if attempt == retries - 1:
                return result
            last = result
        except HTTP_ERRORS as exc:
            last = FragmentResult(
                username=username,
                status=FragmentStatus.ERROR,
                error=type(exc).__name__,
            )
            if attempt == retries - 1:
                return last
        await asyncio.sleep(0.5 * (attempt + 1))
    return last or FragmentResult(username=username, status=FragmentStatus.ERROR, error="unknown")
