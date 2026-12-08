"""ismlar.com — sitemap, harf ro'yxatlari va Top 100 dan ism yig'ish."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from html import unescape
from typing import Any
from urllib.parse import unquote

from handlechecker.modules.names.infrastructure.scrape import NameGender, slug_to_display
from handlechecker.shared.infrastructure.http import AsyncClient, Response

BASE_URL = "https://ismlar.com"
SITEMAP_NAMES = f"{BASE_URL}/sitemap.xml/names"
TOP100_URL = f"{BASE_URL}/top100"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 45.0

_LATIN_NAME_LOC_RE = re.compile(
    r"<loc>https://ismlar\.com/name/([^<]+)</loc>",
    re.IGNORECASE,
)
_NAME_HREF_RE = re.compile(
    r'href="https://ismlar\.com/name/([^"]+)"',
    re.IGNORECASE,
)
_H1_RE = re.compile(
    r"<h1[^>]*>\s*([^<]+?)\s*</h1>",
    re.IGNORECASE | re.DOTALL,
)
_OG_DESC_RE = re.compile(
    r'<meta property="og:description" content="([^"]*)"',
    re.IGNORECASE,
)

_BOY_LETTERS = [
    "A",
    "B",
    "D",
    "E",
    "F",
    "G",
    "H",
    "I",
    "J",
    "K",
    "L",
    "M",
    "N",
    "O",
    "P",
    "Q",
    "R",
    "S",
    "T",
    "U",
    "V",
    "X",
    "Y",
    "Z",
    "Oʻ",
    "Gʻ",
    "Sh",
    "Ch",
]
_GIRL_LETTERS = _BOY_LETTERS.copy()


@dataclass(frozen=True, slots=True)
class IsmlarcomName:
    slug: str
    name: str
    gender: NameGender = NameGender.UNKNOWN
    top100_rank: int | None = None
    meaning: str | None = None
    source_url: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "name": self.name,
            "gender": self.gender.value,
            "top100_rank": self.top100_rank,
            "meaning": self.meaning,
            "views": self.top100_rank or 0,
            "source_url": self.source_url or f"{BASE_URL}/name/{self.slug}",
            "source": "ismlar.com",
        }


def normalize_slug(raw: str) -> str:
    """URL slug → kanonik lotin slug."""
    slug = unquote(raw).strip().strip("/")
    slug = slug.rstrip(".")
    return slug


def slug_key(slug: str) -> str:
    return normalize_slug(slug).lower()


def parse_sitemap_latin_slugs(xml: str) -> list[str]:
    """Faqat /name/{latin} URL lardan sluglar (kirill /uz/name/ dan tashqari)."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in _LATIN_NAME_LOC_RE.findall(xml):
        slug = normalize_slug(raw)
        if not slug or not slug[0].isalpha():
            continue
        key = slug_key(slug)
        if key in seen:
            continue
        seen.add(key)
        out.append(slug)
    return out


def parse_name_links(html: str) -> list[str]:
    slugs: list[str] = []
    seen: set[str] = set()
    for raw in _NAME_HREF_RE.findall(html):
        slug = normalize_slug(raw)
        if not slug:
            continue
        key = slug_key(slug)
        if key in seen:
            continue
        seen.add(key)
        slugs.append(slug)
    return slugs


def parse_name_page(slug: str, html: str) -> IsmlarcomName:
    """Ism sahifasidan display name, gender, ma'no."""
    gender = NameGender.UNKNOWN
    if "text-pink-500" in html:
        gender = NameGender.FEMALE
    elif "text-cyan-500" in html:
        gender = NameGender.MALE

    if gender == NameGender.UNKNOWN:
        lower = html.lower()
        if "qiz bolalarga" in lower or "qiz bolaga" in lower:
            gender = NameGender.FEMALE
        elif "o'g'il bolalarga" in lower or "og'il bolalarga" in lower:
            gender = NameGender.MALE

    name = slug_to_display(slug)
    h1 = _H1_RE.search(html)
    if h1:
        candidate = unescape(h1.group(1)).strip()
        if candidate and len(candidate) <= 80:
            name = candidate

    meaning: str | None = None
    og = _OG_DESC_RE.search(html)
    if og:
        meaning = unescape(og.group(1)).strip() or None

    return IsmlarcomName(
        slug=slug,
        name=name,
        gender=gender,
        meaning=meaning,
        source_url=f"{BASE_URL}/name/{slug}",
    )


async def fetch_sitemap_slugs(client: AsyncClient) -> list[str]:
    resp = await client.get(SITEMAP_NAMES)
    resp.raise_for_status()
    return parse_sitemap_latin_slugs(resp.text)


async def fetch_top100_ranks(client: AsyncClient) -> dict[str, int]:
    resp = await client.get(TOP100_URL)
    resp.raise_for_status()
    ranks: dict[str, int] = {}
    for idx, slug in enumerate(parse_name_links(resp.text), start=1):
        ranks[slug_key(slug)] = idx
    return ranks


_PAGE_LINK_RE = re.compile(r"\?page=(\d+)")


async def fetch_letter_genders(client: AsyncClient) -> dict[str, NameGender]:
    """Harf sahifalaridan slug → gender (barcha sahifalar)."""
    genders: dict[str, NameGender] = {}

    async def letter_kind(kind: str, letter: str) -> None:
        gender = NameGender.MALE if kind == "boy" else NameGender.FEMALE
        base = f"{BASE_URL}/letter/{kind}/{letter}"
        page = 1
        max_page = 1

        while page <= max_page:
            url = base if page == 1 else f"{base}?page={page}"
            resp = await client.get(url)
            if resp.status_code >= 400:
                break
            for slug in parse_name_links(resp.text):
                genders[slug_key(slug)] = gender
            pages = [int(n) for n in _PAGE_LINK_RE.findall(resp.text)]
            if pages:
                max_page = max(max_page, max(pages))
            page += 1

    tasks = [letter_kind("boy", letter) for letter in _BOY_LETTERS]
    tasks += [letter_kind("girl", letter) for letter in _GIRL_LETTERS]
    await asyncio.gather(*tasks)
    return genders


async def fetch_name_detail(
    client: AsyncClient,
    slug: str,
    *,
    semaphore: asyncio.Semaphore | None = None,
) -> IsmlarcomName:
    url = f"{BASE_URL}/name/{slug}"

    async def _get() -> Response:
        return await client.get(url)

    if semaphore:
        async with semaphore:
            resp = await _get()
    else:
        resp = await _get()

    if resp.status_code >= 400:
        return IsmlarcomName(
            slug=slug,
            name=slug_to_display(slug),
            source_url=url,
        )
    return parse_name_page(slug, resp.text)


async def _empty_gender_map() -> dict[str, NameGender]:
    return {}


async def scrape_ismlarcom(
    *,
    limit: int | None = None,
    fetch_details: bool = True,
    use_letters: bool = True,
    workers: int = 8,
    delay_sec: float = 0.12,
) -> list[IsmlarcomName]:
    """
      ismlar.com bazasini yig'ish.

    1. Sitemap — to'liq slug ro'yxati (~19k)
    2. Harf sahifalari — gender (ixtiyoriy, tez)
    3. Top 100 — mashhurlik reytingi
    4. Sahifa scrape — gender + ma'no (ixtiyoriy)
    """
    headers = {"User-Agent": USER_AGENT}
    async with AsyncClient(
        headers=headers,
        timeout=REQUEST_TIMEOUT,
        follow_redirects=True,
    ) as client:
        slugs, top100, letter_genders = await asyncio.gather(
            fetch_sitemap_slugs(client),
            fetch_top100_ranks(client),
            fetch_letter_genders(client) if use_letters else _empty_gender_map(),
        )

        if limit is not None:
            slugs = slugs[:limit]

        if not fetch_details:
            return [
                IsmlarcomName(
                    slug=slug,
                    name=slug_to_display(slug),
                    gender=letter_genders.get(slug_key(slug), NameGender.UNKNOWN),
                    top100_rank=top100.get(slug_key(slug)),
                    source_url=f"{BASE_URL}/name/{slug}",
                )
                for slug in slugs
            ]

        sem = asyncio.Semaphore(workers)

        async def one(slug: str) -> IsmlarcomName:
            item = await fetch_name_detail(client, slug, semaphore=sem)
            key = slug_key(slug)
            rank = top100.get(key)
            gender = item.gender
            if gender == NameGender.UNKNOWN:
                gender = letter_genders.get(key, NameGender.UNKNOWN)
            result = IsmlarcomName(
                slug=item.slug,
                name=item.name,
                gender=gender,
                top100_rank=rank,
                meaning=item.meaning,
                source_url=item.source_url,
            )
            if delay_sec > 0:
                await asyncio.sleep(delay_sec)
            return result

        return list(await asyncio.gather(*(one(s) for s in slugs)))
