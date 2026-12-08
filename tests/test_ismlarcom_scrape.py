"""ismlar.com scrape testlari."""

from handlechecker.modules.names.infrastructure.scrape_ismlarcom import (
    normalize_slug,
    parse_name_links,
    parse_name_page,
    parse_sitemap_latin_slugs,
    slug_key,
)

SITEMAP_SNIPPET = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://ismlar.com/name/Muhammad</loc></url>
  <url><loc>https://ismlar.com/name/Soliha</loc></url>
  <url><loc>https://ismlar.com/uz/name/Муҳаммад</loc></url>
  <url><loc>https://ismlar.com/name/Abbosboy.</loc></url>
</urlset>
"""

PAGE_MALE = """
<h1 class="font-bold text-2xl text-cyan-500 text-cyan-500">
            Muhammad
        </h1>
<p>Ushbu Muhammad ismi asosan o'g'il bolalarga qo'yiladi.</p>
<meta property="og:description" content="Ma'qullangan, hamma tomonlama maqtovga sazovor."/>
"""

PAGE_FEMALE = """
<h1 class="font-bold text-2xl text-cyan-500 text-pink-500">
            Soliha
        </h1>
<p>Ushbu Soliha ismi asosan qiz bolalarga qo'yiladi.</p>
"""


def test_normalize_slug() -> None:
    assert normalize_slug("Abbosboy.") == "Abbosboy"
    assert normalize_slug("Ma%27ruf") == "Ma'ruf"


def test_parse_sitemap_latin_slugs() -> None:
    slugs = parse_sitemap_latin_slugs(SITEMAP_SNIPPET)
    assert slugs == ["Muhammad", "Soliha", "Abbosboy"]


def test_parse_name_links() -> None:
    html = """
    <a href="https://ismlar.com/name/Zubayr">Z</a>
    <a href="https://ismlar.com/name/Muhammad">M</a>
    """
    assert parse_name_links(html) == ["Zubayr", "Muhammad"]


def test_parse_name_page_gender() -> None:
    male = parse_name_page("Muhammad", PAGE_MALE)
    assert male.name == "Muhammad"
    assert male.gender.value == "male"
    assert male.meaning is not None

    female = parse_name_page("Soliha", PAGE_FEMALE)
    assert female.gender.value == "female"


def test_slug_key_casefold() -> None:
    assert slug_key("Muhammad") == slug_key("muhammad")
