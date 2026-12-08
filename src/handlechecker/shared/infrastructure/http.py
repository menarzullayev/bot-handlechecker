"""Scraperlar uchun yupqa HTTP klient (aiohttp ustida).

Javob to'liq o'qib olinadi, shuning uchun chaqiruvchi ``status_code``, ``text`` va ``json()``
bilan oddiy obyekt sifatida ishlaydi. Timeout har bir amalga (ulanish, o'qish) alohida qo'llanadi.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import aiohttp


class HTTPStatusError(Exception):
    """2xx bo'lmagan javob (``raise_for_status``)."""


# `except HTTP_ERRORS` — transport xatolari va status xatosi
HTTP_ERRORS: tuple[type[BaseException], ...] = (aiohttp.ClientError, TimeoutError, HTTPStatusError)


@dataclass(frozen=True, slots=True)
class Response:
    status_code: int
    content: bytes
    encoding: str
    url: str

    @property
    def text(self) -> str:
        return self.content.decode(self.encoding, errors="replace")

    def json(self) -> Any:
        """Content-Type'ga qaramaydi; JSON bo'lmasa ``ValueError``."""
        return json.loads(self.content)

    def raise_for_status(self) -> None:
        if not 200 <= self.status_code < 300:
            raise HTTPStatusError(f"HTTP {self.status_code}: {self.url}")


class AsyncClient:
    """``async with`` bilan ishlatiladi; bitta cookie jar va ulanishlar havzasi."""

    def __init__(
        self,
        *,
        headers: dict[str, str] | None = None,
        timeout: float | aiohttp.ClientTimeout = 5.0,
        follow_redirects: bool = False,
        max_connections: int = 100,
        force_close: bool = False,
    ) -> None:
        if not isinstance(timeout, aiohttp.ClientTimeout):
            timeout = aiohttp.ClientTimeout(total=None, connect=timeout, sock_read=timeout)
        self._headers = headers
        self._timeout = timeout
        self._follow_redirects = follow_redirects
        self._max_connections = max_connections
        self._force_close = force_close
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> AsyncClient:
        self._session = aiohttp.ClientSession(
            headers=self._headers,
            timeout=self._timeout,
            connector=aiohttp.TCPConnector(
                limit=self._max_connections, force_close=self._force_close
            ),
            trust_env=True,
        )
        return self

    async def __aexit__(self, *_exc: object) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def request(self, method: str, url: str, **kwargs: Any) -> Response:
        if self._session is None:
            raise RuntimeError("AsyncClient faqat `async with` ichida ishlaydi")
        async with self._session.request(
            method, url, allow_redirects=self._follow_redirects, **kwargs
        ) as resp:
            content = await resp.read()
            return Response(resp.status, content, resp.charset or "utf-8", str(resp.url))

    async def get(self, url: str, **kwargs: Any) -> Response:
        return await self.request("GET", url, **kwargs)

    async def post(self, url: str, **kwargs: Any) -> Response:
        return await self.request("POST", url, **kwargs)
