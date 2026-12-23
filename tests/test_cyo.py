"""Create your own ring: settings, then a diamond that fits."""

from __future__ import annotations

import pytest
from shopping_agent.backend import NotOffered
from shopping_agent.types import SearchFilters, ShoppingSessionContext

from friendly_agent.backend import FriendlyBackend
from friendly_agent.backend.cyo import filters as cyo
from friendly_agent.backend.loose_diamond import filters as diamonds
from friendly_agent.backend.shared import values


SESSION = ShoppingSessionContext(session_id="t", user_id="dev-user")


@pytest.fixture
async def backend():
    b = FriendlyBackend()
    yield b
    await b.http.aclose()


async def test_diamond_search_needs_a_setting() -> None:
    f = SearchFilters(attributes={"kind": "diamond", "shape": "round"})
    with pytest.raises(NotOffered):
        await FriendlyBackend().search_products(SESSION, "", f)


def test_style_names_are_normalised_to_the_sites_slugs() -> None:
    assert cyo.style("Hidden Halo") == "hidden-halo"
    assert cyo.style("side stone") == "side-stone"
    assert cyo.style("three_stone") == "three-stone"
    assert cyo.style("Twisted") == "twisted"
    assert cyo.style("  ") is None and cyo.style(None) is None


@pytest.mark.network
async def test_live_cyo_flow() -> None:
    be = FriendlyBackend()
    settings = await be.search_products(
        SESSION, "", SearchFilters(attributes={"kind": "setting", "style": "Halo", "shape": "round"})
    )
    assert settings and "round" in settings[0].attributes["fits_shapes"]
    setting = settings[0]
    stones = await be.search_products(
        SESSION, "",
        SearchFilters(max_price=2000, attributes={
            "kind": "diamond", "setting_id": setting.product_id,
            "shape": "round", "carat_from": "1", "carat_to": "2",
        }),
        limit=3,
    )  # fmt: skip
    assert stones and all(s.price <= 2000 for s in stones)
    assert stones[0].attributes["certificate_lab"]
    details = await be.get_product_details(SESSION, setting.product_id)
    assert details and details.attributes["fits_shapes"]


@pytest.mark.network
async def test_live_incompatible_shape_refused() -> None:
    be = FriendlyBackend()
    settings = await be.search_products(SESSION, "", SearchFilters(attributes={"kind": "setting"}), limit=50)
    no_heart = next((s for s in settings if "heart" not in s.attributes["fits_shapes"]), None)
    assert no_heart, "expected at least one setting that does not take hearts"
    with pytest.raises(NotOffered):
        await be.search_products(
            SESSION, "",
            SearchFilters(attributes={"kind": "diamond", "setting_id": no_heart.product_id, "shape": "heart"}),
        )  # fmt: skip


@pytest.mark.network
async def test_live_all_pages_are_read() -> None:
    be = FriendlyBackend()
    got = await be.search_products(
        SESSION, "", SearchFilters(attributes={"kind": "setting", "style": "Halo"}), limit=500
    )
    assert len(got) > 14  # more than one page of the list
    cheapest = await be.search_products(
        SESSION, "", SearchFilters(sort="price_asc", attributes={"kind": "setting", "style": "Halo"}), limit=1
    )  # fmt: skip
    assert cheapest[0].price == min(p.price for p in got)


@pytest.mark.network
async def test_live_name_search() -> None:
    be = FriendlyBackend()
    got = await be.search_products(
        SESSION, "Liora Cascade", SearchFilters(attributes={"kind": "setting"}), limit=5
    )
    assert got and all("liora" in p.title.lower() for p in got)


@pytest.mark.network
async def test_live_diamond_price_filter_and_sort() -> None:
    be = FriendlyBackend()
    settings = await be.search_products(
        SESSION, "", SearchFilters(attributes={"kind": "setting", "shape": "round"}), limit=1
    )
    base = {"kind": "diamond", "setting_id": settings[0].product_id, "shape": "round",
            "carat_from": "1.4", "carat_to": "1.6"}  # fmt: skip
    cheap = await be.search_products(
        SESSION, "", SearchFilters(max_price=500, attributes=base), limit=10
    )
    assert cheap and all(s.price <= 500 for s in cheap)
    top = await be.search_products(
        SESSION, "", SearchFilters(sort="price_desc", attributes=base), limit=3
    )
    assert top[0].price > 2000  # the most expensive 1.4-1.6ct stones, not the cheapest page


@pytest.mark.network
async def test_spaced_style_works_and_unknown_style_is_not_an_outage() -> None:
    backend, session = FriendlyBackend(), ShoppingSessionContext(session_id="t", user_id="dev-user")
    found = await backend.search_products(
        session, "setting", SearchFilters(attributes={"kind": "setting", "style": "hidden halo"}), 3
    )
    assert found
    with pytest.raises(NotOffered, match="hidden-halo"):
        await backend.search_products(
            session, "setting", SearchFilters(attributes={"kind": "setting", "style": "pave"}), 3
        )


@pytest.mark.network
async def test_every_setting_filter_value_is_accepted(backend) -> None:
    async def total(**params) -> int:
        page = await backend.client.get(
            "/api/us/config/setting/list", Category="ring", page=1, **params
        )
        return page["total"]

    everything = await total()
    for style in cyo.STYLES:
        assert 0 < await total(Style=style) <= everything, style
    for key, values in [
        ("BandWidth", cyo.BAND_WIDTHS), ("Profile", cyo.PROFILES),
        ("AccentSpread", cyo.ACCENT_SPREADS), ("AccentCarat", cyo.ACCENT_CARATS),
    ]:  # fmt: skip
        for value in values:
            assert 0 < await total(**{key: value}) < everything, (key, value)


@pytest.mark.network
async def test_the_agent_can_use_the_spellings_people_type(backend) -> None:
    session = ShoppingSessionContext(session_id="t", user_id="dev-user")
    setting = "setting:8497"
    found = await backend.search_products(
        session,
        "diamond",
        SearchFilters(
            attributes={
                "kind": "diamond", "setting_id": setting, "shape": "Round",
                "color": "d-f", "clarity": "vs2-fl", "cut": "ideal, excellent",
                "report": "igi", "score": "signature", "sort": "carat_desc",
            }
        ),
        3,
    )  # fmt: skip
    assert found
    with pytest.raises(NotOffered, match="Valid"):
        await backend.search_products(
            session,
            "diamond",
            SearchFilters(attributes={"kind": "diamond", "setting_id": setting, "color": "Z"}),
            3,
        )
    twisted = await backend.search_products(
        session, "setting", SearchFilters(attributes={"kind": "setting", "style": "Twisted"}), 3
    )
    assert twisted


def test_other_normalisers() -> None:
    assert cyo.style("Hidden Halo") == "hidden-halo" and cyo.style("Twisted") == "twisted"
    assert values.shape(" Oval ") == "oval" and values.shape("") is None
    assert values.one_of("igi", diamonds.REPORTS, "report") == "IGI"
    assert values.one_of("above 4mm", cyo.BAND_WIDTHS, "band") == "Above-4mm"
    assert diamonds.diamond_sort("price_asc") == "PriceLow"
    for bad, call in [
        ("pave", cyo.style), ("hexagon", values.shape), ("CutHigh", diamonds.diamond_sort),
    ]:  # fmt: skip
        with pytest.raises(NotOffered):
            call(bad)
