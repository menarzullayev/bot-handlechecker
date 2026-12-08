"""Fragment searchAuctions HTML klassifikatsiyasi."""

from __future__ import annotations

from handlechecker.modules.fragment.infrastructure.scrape import (
    FragmentStatus,
    classify_fragment_search_html,
)

EMIGRATSIYA_HTML = """
<tr class="tm-row-selectable">
  <td>
    <div class="table-cell-value-row">
      <div class="table-cell-status-thin thin-only tm-status-avail">Available</div>
    </div>
    <div class="table-cell-desc"><span class="subdomain">emigratsiya</span></div>
  </td>
  <td><div class="table-cell-value tm-value icon-before icon-ton">100</div></td>
  <td><div class="table-cell-value tm-value tm-status-avail">Available</div></td>
</tr>
"""

DAMIN_HTML = """
<tr class="tm-row-selectable">
  <td>
    <a href="/username/damin" class="table-cell">
      <div class="table-cell-value-row">
        <div class="table-cell-value tm-value">@damin</div>
        <div class="table-cell-status-thin thin-only tm-status-unavail">Sold</div>
      </div>
      <div class="table-cell-desc"><span class="subdomain">damin</span></div>
    </a>
  </td>
  <td><div class="table-cell-value tm-value icon-before icon-ton">104</div></td>
  <td><div class="table-cell-value tm-value tm-status-unavail">Sold</div></td>
</tr>
"""

JOYLASHGAN_HTML = """
<tr class="tm-row-selectable js-auction-unavail" data-username="@joylashgan">
  <td>
    <div class="table-cell-status-thin thin-only tm-status-unavail">Unavailable</div>
    <div class="table-cell-desc"><span class="subdomain">joylashgan</span></div>
  </td>
  <td><div class="table-cell-value tm-value tm-status-unavail">Unavailable</div></td>
</tr>
"""


def test_emigratsiya_available() -> None:
    result = classify_fragment_search_html("emigratsiya", EMIGRATSIYA_HTML)
    assert result.status == FragmentStatus.AVAILABLE
    assert result.should_filter
    assert result.min_bid_ton == "100"


def test_joylashgan_unlisted() -> None:
    result = classify_fragment_search_html("joylashgan", JOYLASHGAN_HTML)
    assert result.status == FragmentStatus.UNLISTED
    assert result.is_unlisted
    assert not result.should_filter


def test_damin_sold() -> None:
    result = classify_fragment_search_html("damin", DAMIN_HTML)
    assert result.status == FragmentStatus.SOLD
    assert result.raw_status == "Sold"
    assert result.should_filter
    assert result.min_bid_ton == "104"


def test_missing_row_is_unlisted() -> None:
    result = classify_fragment_search_html("notfound", "<table><tbody></tbody></table>")
    assert result.status == FragmentStatus.UNLISTED


def test_empty_search_list_falls_back_to_username_page() -> None:
    """Fragment ba'zan [] qaytaradi — /username/ endpointiga o'tiladi."""
    import asyncio
    from unittest.mock import AsyncMock, MagicMock

    from handlechecker.modules.fragment.infrastructure.scrape import (
        FragmentApiSession,
        fetch_fragment_status,
    )

    client = MagicMock()
    search_resp = MagicMock()
    search_resp.status_code = 200
    search_resp.json.return_value = []

    username_resp = MagicMock()
    username_resp.status_code = 200
    username_resp.json.return_value = {
        "h": '<span class="tm-section-header-status tm-status-unavail">Sold</span>'
        '<div class="table-cell-value tm-value icon-before icon-ton">104</div>',
    }

    client.post = AsyncMock(return_value=search_resp)
    client.get = AsyncMock(return_value=username_resp)
    session = FragmentApiSession(api_url="https://fragment.com/api?hash=abc")

    result = asyncio.run(fetch_fragment_status(client, "damin", session=session, retries=1))
    assert result.status == FragmentStatus.SOLD
    assert result.raw_status == "Sold"
    client.get.assert_awaited_once()
