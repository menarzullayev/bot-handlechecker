"""ismlarim.uz scrape testlari."""

from handlechecker.modules.names.infrastructure.scrape import (
    parse_name_page,
    parse_sitemap_xml,
    slug_to_display,
)

SITEMAP_SNIPPET = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://ismlarim.uz/uz/name/muhammad</loc></url>
  <url><loc>https://ismlarim.uz/uz/name/soliha</loc></url>
  <url><loc>https://ismlarim.uz/uz/name/muhammad</loc></url>
</urlset>
"""

PAGE_SNIPPET = r"""
"name\":\"Muhammad / Muxammad\"
"slug\":\"muhammad\"
"gender\":\"male\"
"views\":1925
"""


def test_parse_sitemap_xml() -> None:
    slugs = parse_sitemap_xml(SITEMAP_SNIPPET)
    assert slugs == ["muhammad", "soliha"]


def test_slug_to_display() -> None:
    assert slug_to_display("muhammad") == "Muhammad"
    assert slug_to_display("aysultan-er") == "Aysultan Er"


def test_clean_display_name() -> None:
    from handlechecker.modules.names.application.pipeline import clean_display_name

    assert clean_display_name("Marhabo (Marxabo)") == "Marhabo"
    assert clean_display_name("Muhammad / Muxammad") == "Muhammad"
    assert clean_display_name("Oysulton (erkak ismi)") == "Oysulton"


def test_parse_name_page() -> None:
    row = parse_name_page("muhammad", PAGE_SNIPPET)
    assert row.slug == "muhammad"
    assert row.gender.value == "male"
    assert row.views == 1925
    assert "Muhammad" in row.name
