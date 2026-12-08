"""Transport contract of the scrapers, checked against a real local HTTP server.

``client_lib`` resolves to whatever module provides ``AsyncClient`` to the scrapers, so the same
tests run before and after the HTTP library is replaced.
"""

from __future__ import annotations

import asyncio
import importlib
from typing import Any

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from handlechecker.modules.fragment.application import filter as fragment_filter
from handlechecker.modules.fragment.infrastructure import scrape as fragment
from handlechecker.modules.names.infrastructure import scrape as ismlarim
from handlechecker.modules.names.infrastructure import scrape_ismlarcom as ismlarcom
from handlechecker.modules.tme.infrastructure import scrape as tme

client_lib = getattr(tme, "httpx", None) or importlib.import_module(
    "handlechecker.shared.infrastructure.http"
)


def serve(handler: Any, scenario: Any) -> Any:
    """Run ``scenario(base_url)`` against a server on a host *name* (cookie jars ignore bare IPs)."""

    async def main() -> Any:
        seen = []

        async def record(request: Any) -> Any:
            seen.append(
                {
                    "method": request.method,
                    "path": request.path_qs,
                    "headers": dict(request.headers),
                    "body": (await request.read()).decode(),
                }
            )
            return await handler(request)

        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", record)
        server = TestServer(app, host="127.0.0.1")
        await server.start_server()
        try:
            return await scenario(f"http://localhost:{server.port}"), seen
        finally:
            await server.close()

    return asyncio.run(main())


def client(**kwargs: Any) -> Any:
    return client_lib.AsyncClient(
        timeout=kwargs.pop("timeout", 5.0), follow_redirects=True, **kwargs
    )


TAKEN = '<div class="tgme_page_title"><span dir="auto">Someone</span></div>'


def test_tme_taken_after_redirect(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: Any) -> Any:
        if request.path == "/damin":
            raise web.HTTPFound("/real")
        return web.Response(text=TAKEN, content_type="text/html")

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(tme, "TME_URL", base + "/{username}")
        async with client(headers={"User-Agent": "ua-test", "Accept-Language": "en"}) as c:
            return await tme.fetch_tme_status(c, "damin")

    result, seen = serve(handler, scenario)
    assert result.status == tme.TmeStatus.TAKEN and result.page_title == "Someone"
    assert [s["path"] for s in seen] == ["/damin", "/real"]
    assert seen[1]["headers"]["User-Agent"] == "ua-test"
    assert seen[1]["headers"]["Accept-Language"] == "en"


def test_tme_server_error_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(_request: Any) -> Any:
        return web.Response(status=500, text="boom")

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(tme, "TME_URL", base + "/{username}")
        async with client() as c:
            return await tme.fetch_tme_status(c, "damin", retries=3)

    result, seen = serve(handler, scenario)
    assert (result.status, result.error, result.http_status) == (
        tme.TmeStatus.ERROR,
        "http_500",
        500,
    )
    assert len(seen) == 3


def test_tme_transport_failures_become_error_results(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: Any) -> Any:
        request.transport.close()
        return web.Response()

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(tme, "TME_URL", base + "/{username}")
        async with client() as c:
            dropped = await tme.fetch_tme_status(c, "damin", retries=2)
        monkeypatch.setattr(tme, "TME_URL", "http://127.0.0.1:9/{username}")
        async with client() as c:
            refused = await tme.fetch_tme_status(c, "damin", retries=1)
        return dropped, refused

    (dropped, refused), seen = serve(handler, scenario)
    assert dropped.status == refused.status == tme.TmeStatus.ERROR
    assert dropped.error and refused.error and dropped.http_status is None
    assert len(seen) >= 2


def test_tme_timeout_becomes_error_result(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(_request: Any) -> Any:
        await asyncio.sleep(1.0)
        return web.Response(text="late")

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(tme, "TME_URL", base + "/{username}")
        async with client(timeout=0.2) as c:
            return await tme.fetch_tme_status(c, "damin", retries=1)

    result, _ = serve(handler, scenario)
    assert result.status == tme.TmeStatus.ERROR
    assert "Timeout" in result.error


ROW = (
    '<tr class="tm-row-selectable"><span class="subdomain">damin</span>'
    '<div class="table-cell-status-thin x">Sold</div><i class="icon-before icon-ton">104</i></tr>'
)


def test_fragment_bootstrap_cookie_and_search_form(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: Any) -> Any:
        if request.method == "GET":
            response = web.Response(
                text='{"apiUrl":"\\/api?hash=abc123"}', content_type="text/html"
            )
            response.set_cookie("stel_ssid", "cookie-1")
            return response
        # not application/json on purpose: the parser must not depend on the content type
        return web.json_response({"ok": True, "html": ROW}, content_type="text/html")

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(fragment, "FRAGMENT_BASE_URL", base)
        async with client() as c:
            session = await fragment.bootstrap_fragment_session(c)
            return (
                session.api_url,
                await fragment.fetch_fragment_status(c, "damin", session=session, retries=1),
                base,
            )

    (api_url, result, base), seen = serve(handler, scenario)
    assert api_url == f"{base}/api?hash=abc123"
    assert (result.status, result.min_bid_ton, result.http_status) == (
        fragment.FragmentStatus.SOLD,
        "104",
        200,
    )
    post = seen[1]
    assert post["method"] == "POST" and post["path"] == "/api?hash=abc123"
    assert post["headers"]["Content-Type"].startswith("application/x-www-form-urlencoded")
    assert post["body"] == "method=searchAuctions&type=usernames&query=damin&filter=&sort="
    assert "stel_ssid=cookie-1" in post["headers"]["Cookie"]


def test_fragment_bootstrap_rejects_error_status(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(_request: Any) -> Any:
        return web.Response(status=403, text='{"apiUrl":"\\/api?hash=abc123"}')

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(fragment, "FRAGMENT_BASE_URL", base)
        async with client() as c:
            try:
                await fragment.bootstrap_fragment_session(c)
            except Exception as exc:
                return str(exc)
        return None

    message, _ = serve(handler, scenario)
    assert message and "403" in message


def test_fragment_username_page_headers_and_bad_json(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: Any) -> Any:
        if request.method == "POST":
            return web.json_response([])
        return web.Response(text="<html>not json</html>", status=200)

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(fragment, "FRAGMENT_BASE_URL", base)
        async with client() as c:
            session = fragment.FragmentApiSession(api_url=base + "/api?hash=1")
            return await fragment.fetch_fragment_status(c, "damin", session=session, retries=1)

    result, seen = serve(handler, scenario)
    assert (result.status, result.error, result.http_status) == (
        fragment.FragmentStatus.ERROR,
        "invalid_json",
        200,
    )
    page = seen[1]
    assert page["path"] == "/username/damin"
    assert page["headers"]["X-Requested-With"] == "XMLHttpRequest"
    assert page["headers"]["X-AJ-Referer"].endswith("/?query=%40damin")


class _Cache:
    def __init__(self) -> None:
        self.rows: list[Any] = []

    def put_many(self, rows: Any) -> Any:
        self.rows.extend(rows)

    def commit(self) -> Any:
        pass


def test_fragment_batch_uses_its_own_client(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: Any) -> Any:
        if request.method == "GET":
            return web.Response(text='{"apiUrl":"\\/api?hash=abc"}')
        return web.json_response({"ok": True, "html": "<table></table>"})

    cache: Any = _Cache()

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(fragment, "FRAGMENT_BASE_URL", base)
        return await fragment_filter._run_fragment_batch(["a1", "b2", "c3"], cache, workers=2)

    done, seen = serve(handler, scenario)
    assert done is True
    assert sorted(r.username for r in cache.rows) == ["a1", "b2", "c3"]
    assert {r.status for r in cache.rows} == {fragment.FragmentStatus.UNLISTED}
    assert all(s["headers"]["User-Agent"] == fragment.USER_AGENT for s in seen)
    assert all(s["headers"]["Accept-Language"] == "en" for s in seen)


def test_scrape_ismlarim_end_to_end(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: Any) -> Any:
        if request.path == "/sitemap-uz.xml":
            return web.Response(
                text="<loc>https://ismlarim.uz/uz/name/ali</loc><loc>https://ismlarim.uz/uz/name/vali</loc>"
            )
        if request.path == "/uz/name/vali":
            return web.Response(status=404, text="no")
        return web.Response(text='gender\\":\\"male\\" views\\":42', content_type="text/html")

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(ismlarim, "BASE_URL", base)
        monkeypatch.setattr(ismlarim, "SITEMAP_UZ", base + "/sitemap-uz.xml")
        return await ismlarim.scrape_ismlarim(delay_sec=0)

    names, seen = serve(handler, scenario)
    assert [(n.slug, n.gender.value, n.views) for n in names] == [
        ("ali", "male", 42),
        ("vali", "unknown", 0),
    ]
    assert all(s["headers"]["User-Agent"] == ismlarim.USER_AGENT for s in seen)


def test_scrape_ismlarim_sitemap_error_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(_request: Any) -> Any:
        return web.Response(status=500)

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(ismlarim, "SITEMAP_UZ", base + "/sitemap-uz.xml")
        try:
            await ismlarim.scrape_ismlarim(delay_sec=0)
        except Exception as exc:
            return str(exc)
        return None

    message, _ = serve(handler, scenario)
    assert message and "500" in message


def test_scrape_ismlarcom_end_to_end(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(request: Any) -> Any:
        if request.path == "/sitemap.xml/names":
            return web.Response(
                text="<loc>https://ismlar.com/name/Ali</loc><loc>https://ismlar.com/name/Vali</loc>"
            )
        if request.path == "/top100":
            return web.Response(text='<a href="/name/Ali">Ali</a>')
        if request.path.startswith("/letter/"):
            return web.Response(status=404)
        return web.Response(status=404)

    async def scenario(base: Any) -> Any:
        monkeypatch.setattr(ismlarcom, "BASE_URL", base)
        monkeypatch.setattr(ismlarcom, "SITEMAP_NAMES", base + "/sitemap.xml/names")
        monkeypatch.setattr(ismlarcom, "TOP100_URL", base + "/top100")
        return await ismlarcom.scrape_ismlarcom(delay_sec=0)

    names, seen = serve(handler, scenario)
    assert sorted(n.slug.lower() for n in names) == ["ali", "vali"]
    assert any(s["path"].startswith("/letter/") for s in seen)
