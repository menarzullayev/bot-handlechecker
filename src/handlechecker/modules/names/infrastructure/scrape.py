"""ismlarim.uz — sitemap va ism sahifalaridan ma'lumot yig'ish."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from enum import StrEnum
from html import unescape
from typing import Any

from handlechecker.shared.infrastructure.http import AsyncClient, Response

BASE_URL = "https://ismlarim.uz"
SITEMAP_UZ = f"{BASE_URL}/sitemap-uz.xml"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 25.0

_NAME_LOC_RE = re.compile(r"<loc>https://ismlarim.uz/uz/name/([^<]+)</loc>", re.IGNORECASE)
_GENDER_RE = re.compile(r'gender\\":\\"(male|female)\\"')
_VIEWS_RE = re.compile(r'views\\":(\d+)')
_DISPLAY_RE = re.compile(r'name\\":\\"([^"\\]+)\\"')
_SLUG_RE = re.compile(r'slug\\":\\"([^"\\]+)\\"')


class NameGender(StrEnum):
    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class IsmlarimName:
    slug: str
    name: str
    gender: NameGender = NameGender.UNKNOWN
    views: int = 0
    source_url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "name": self.name,
            "gender": self.gender.value,
            "views": self.views,
            "source_url": self.source_url or f"{BASE_URL}/uz/name/{self.slug}",
        }


def slug_to_display(slug: str) -> str:
    """URL slug → ko'rinadigan ism (fallback)."""
    parts = slug.replace("-", " ").replace("_", " ").split()
    return " ".join(p.capitalize() for p in parts if p)


def parse_name_page(slug: str, html: str) -> IsmlarimName:
    """Ism sahifasidan gender, views, display name ajratadi."""
    gender = NameGender.UNKNOWN
    g_m = _GENDER_RE.search(html)
    if g_m:
        gender = NameGender.MALE if g_m.group(1) == "male" else NameGender.FEMALE

    views = 0
    v_m = _VIEWS_RE.search(html)
    if v_m:
        views = int(v_m.group(1))

    name = slug_to_display(slug)
    # display name: slug bilan mos, meta nomlardan tashqari
    slug_hits = [s for s in _SLUG_RE.findall(html) if s == slug]
    if slug_hits:
        for raw in _DISPLAY_RE.findall(html):
            if raw.startswith(("google", "Next.", "next-", "twitter:", "viewport")):
                continue
            if "/" in raw or len(raw) < 2:
                continue
            if slug.replace("-", "") in raw.lower().replace(" ", "").replace("'", "").replace(
                "ʻ", ""
            ):
                name = unescape(raw)
                break
            if raw[0].isupper() and len(raw) <= 40:
                name = unescape(raw)
                break

    return IsmlarimName(
        slug=slug,
        name=name,
        gender=gender,
        views=views,
        source_url=f"{BASE_URL}/uz/name/{slug}",
    )


def parse_sitemap_xml(xml: str) -> list[str]:
    """sitemap-uz.xml dan ism sluglarini qaytaradi."""
    slugs = _NAME_LOC_RE.findall(xml)
    seen: set[str] = set()
    out: list[str] = []
    for slug in slugs:
        slug = slug.strip().lower()
        if slug and slug not in seen:
            seen.add(slug)
            out.append(slug)
    return out


async def fetch_sitemap_slugs(client: AsyncClient) -> list[str]:
    resp = await client.get(SITEMAP_UZ)
    resp.raise_for_status()
    return parse_sitemap_xml(resp.text)


async def fetch_name_detail(
    client: AsyncClient,
    slug: str,
    *,
    semaphore: asyncio.Semaphore | None = None,
) -> IsmlarimName:
    url = f"{BASE_URL}/uz/name/{slug}"

    async def _get() -> Response:
        return await client.get(url)

    if semaphore:
        async with semaphore:
            resp = await _get()
    else:
        resp = await _get()

    if resp.status_code >= 400:
        return IsmlarimName(
            slug=slug,
            name=slug_to_display(slug),
            source_url=url,
        )
    return parse_name_page(slug, resp.text)


async def scrape_ismlarim(
    *,
    limit: int | None = None,
    fetch_details: bool = True,
    workers: int = 8,
    delay_sec: float = 0.15,
) -> list[IsmlarimName]:
    """Sitemap + ixtiyoriy sahifa scrape."""
    headers = {"User-Agent": USER_AGENT}
    async with AsyncClient(
        headers=headers,
        timeout=REQUEST_TIMEOUT,
        follow_redirects=True,
    ) as client:
        slugs = await fetch_sitemap_slugs(client)
        if limit is not None:
            slugs = slugs[:limit]

        if not fetch_details:
            return [
                IsmlarimName(slug=s, name=slug_to_display(s), source_url=f"{BASE_URL}/uz/name/{s}")
                for s in slugs
            ]

        sem = asyncio.Semaphore(workers)
        names: list[IsmlarimName] = []

        async def one(slug: str) -> IsmlarimName:
            item = await fetch_name_detail(client, slug, semaphore=sem)
            if delay_sec > 0:
                await asyncio.sleep(delay_sec)
            return item

        results = await asyncio.gather(*(one(s) for s in slugs))
        names.extend(results)
        return names
