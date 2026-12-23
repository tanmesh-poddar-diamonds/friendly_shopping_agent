"""Fine jewelry: filter spellings (offline), search and details (live)."""

from __future__ import annotations

import pytest
from shopping_agent.backend import NotOffered
from shopping_agent.types import SearchFilters, ShoppingSessionContext

from friendly_agent.backend import FriendlyBackend
from friendly_agent.backend.fine_jewelry import filters as fx
from friendly_agent.backend.fine_jewelry.mappers import product_id

SESSION = ShoppingSessionContext(session_id="t", user_id="dev-user")


@pytest.fixture
async def backend():
    b = FriendlyBackend()
    yield b
    await b.http.aclose()


@pytest.mark.parametrize(
    ("call", "raw", "expected"),
    [
        (fx.category, "stud earrings", "Stud-earring"),
        (fx.category, "Eternity Rings", "Full-eternity-ring"),
        (fx.category, "hoop earring, huggie earring", "Hoop-earring,Huggie-earring"),
        (fx.category, "bracelets", "Tennis-bracelet,Fashion-bracelet,Openable-bangle"),
        (fx.category, "women's wedding rings", "Band-ring"),
        (fx.color, "Lemon Yellow", "treated_yellow"),
        (fx.color, "black diamond", "black"),
        (fx.metal, "14k rose gold", "14KtRoseGold"),
        (fx.metal, "14KtWhiteGold", "14KtWhiteGold"),
        (fx.carat, "2ct", "2"),
    ],
)  # fmt: skip
def test_spellings(call, raw: str, expected: str) -> None:
    assert call(raw) == expected


@pytest.mark.parametrize(
    ("call", "raw"),
    [(fx.category, "tiaras"), (fx.color, "red"), (fx.metal, "rose gold"),
     (fx.carat, "0.5"), (fx.sort, "Bestseller"), (fx.shape, "hexagon")],
)  # fmt: skip
def test_bad_values_are_refused(call, raw: str) -> None:
    with pytest.raises(NotOffered, match="Valid"):
        call(raw)


def test_ids_keep_the_variant() -> None:
    assert product_id("/stud-earrings/a-b-x1") == "jewelry:a-b-x1"
    assert product_id("/stud-earrings/a-b-x1?variant=pt-200ct") == "jewelry:a-b-x1~pt-200ct"


async def find(backend, limit=5, max_price=None, sort="relevance", **attrs):
    f = SearchFilters(max_price=max_price, sort=sort, attributes={"kind": "jewelry", **attrs})
    return await backend.search_products(SESSION, "", f, limit)


@pytest.mark.network
async def test_every_category_and_color_is_accepted(backend) -> None:
    async def total(**params) -> int:
        page = await backend.client.get("/api/us/config/shop/lister-cards", page=1, **params)
        return page["total"]

    for slug in fx.CATEGORIES:
        assert await total(Style=slug) > 0, slug
    for color in fx.COLORS:
        assert await total(FancyColor=color) > 0, color


@pytest.mark.network
async def test_live_price_limit_sort_and_details(backend) -> None:
    got = await find(backend, category="stud earrings", max_price=1000, sort="price_desc")
    prices = [p.price for p in got]
    assert prices and prices == sorted(prices, reverse=True) and prices[0] <= 1000
    detail = await backend.get_product_details(SESSION, got[0].product_id)
    assert detail and detail.price == got[0].price and detail.long_description


@pytest.mark.network
async def test_live_colored_detail_keeps_the_list_price(backend) -> None:
    got = await find(backend, category="stud earrings", color="cherry cognac", limit=1)
    detail = await backend.get_product_details(SESSION, got[0].product_id)
    assert detail.price == got[0].price
    assert await FriendlyBackend().get_product_details(SESSION, got[0].product_id) is None


@pytest.mark.network
async def test_live_name_search_and_unknown_id(backend) -> None:
    got = await find(backend, category="fashion bracelets", name="Paula")
    assert got and all("paula" in p.title.lower() for p in got)
    assert await backend.get_product_details(SESSION, "jewelry:no-such-piece") is None
    assert await backend.get_product_details(SESSION, "jewelry:../../x") is None
