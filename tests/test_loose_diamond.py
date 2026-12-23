"""Diamond filter spellings and agreement with the site; loose search."""

from __future__ import annotations

import pytest
from shopping_agent.backend import NotOffered
from shopping_agent.types import SearchFilters, ShoppingSessionContext

from friendly_agent.backend import FriendlyBackend
from friendly_agent.backend.loose_diamond import filters as fx
from friendly_agent.backend.shared import values


SESSION = ShoppingSessionContext(session_id="t", user_id="dev-user")


@pytest.fixture
async def backend():
    b = FriendlyBackend()
    yield b
    await b.http.aclose()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("D-F", "D,E,F"), ("d to f", "D,E,F"), ("D, E ,F", "D,E,F"), ("D E F", "D,E,F"),
        ("j-d", "D,E,F,G,H,I,J"), ("D", "D"),
    ],
)  # fmt: skip
def test_color_spellings(raw: str, expected: str) -> None:
    assert fx.grades(raw, fx.COLORS, "color") == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Ideal, Very Good", "ID,VG"), ("excellent and good", "EX,GD"), ("G", "GD"),
        ("Good", "GD"), ("id,ex,vg,gd", "ID,EX,VG,GD"), ("Fair", "FR"),
    ],
)  # fmt: skip
def test_cut_names_map_to_the_codes_the_api_wants(raw: str, expected: str) -> None:
    assert fx.grades(raw, fx.CUTS, "cut") == expected


def test_default_cut_uses_the_real_code_for_good() -> None:
    assert fx.DEFAULT_CUT.split(",") == ["ID", "EX", "VG", "GD"]
    assert all(c in fx.CUTS for c in fx.DEFAULT_CUT.split(","))


def test_clarity_range() -> None:
    assert fx.grades("VS2-FL", fx.CLARITIES, "clarity") == "FL,IF,VVS1,VVS2,VS1,VS2"


@pytest.mark.parametrize("raw", ["Z", "D-Z", "red"])
def test_bad_color_names_the_valid_ones(raw: str) -> None:
    with pytest.raises(NotOffered, match="D, E, F"):
        fx.grades(raw, fx.COLORS, "color")


@pytest.mark.network
async def test_vocabulary_matches_the_sites_own_filter_definitions(backend) -> None:
    mm = await backend.client.get("/api/us/diamond/filter/min-max", module_type="cyo")
    assert {s["url"].lower() for s in mm["shape"]} == set(values.SHAPES)
    assert tuple(mm["color"]["values"]) == fx.COLORS
    assert tuple(mm["clarity"]["values"]) == fx.CLARITIES
    assert tuple(mm["cut"]["values"]) == fx.CUTS
    assert tuple(mm["polish"]["values"]) == fx.POLISHES
    assert tuple(mm["symmetry"]["values"]) == fx.SYMMETRIES
    assert tuple(r["url"] for r in mm["report"]) == fx.REPORTS
    assert tuple(r["url"] for r in mm["diamond_score"]) == fx.SCORES
    offered = {o["url"] for g in mm["sort"] for o in g["options"]} | {s["url"] for s in mm["sortV2"]}
    assert set(fx.DIAMOND_SORTS.values()) <= offered


@pytest.mark.network
async def test_every_diamond_filter_value_is_accepted(backend) -> None:
    async def total(**params) -> int:
        page = await backend.client.get("/api/us/diamond/filter/loose", page=1, **params)
        return page["total"]

    base = await total(Shape="Round")
    for shape in values.SHAPES:
        assert await total(Shape=shape.capitalize()) > 0, shape
    assert await total(Shape="round") == 0  # why every shape is capitalised
    for report in fx.REPORTS:
        assert 0 < await total(Shape="Round", Report=report) < base, report
    for score in fx.SCORES:
        assert 0 < await total(Shape="Round", DiamondScore=score) <= base, score
    for cut in fx.CUTS:
        assert await total(Shape="Round", Cut=cut) > 0, cut
    assert await total(Shape="Round", Cut="G") == 0  # why the code for good is GD
    for color in fx.COLORS:
        assert await total(Shape="Round", Color=color) > 0, color
    for clarity in fx.CLARITIES:
        assert await total(Shape="Round", Clarity=clarity) > 0, clarity
    assert 0 < await total(Shape="Oval", LWRatioFrom=1.3, LWRatioTo=1.5) < await total(Shape="Oval")


@pytest.mark.network
async def test_live_loose_search_needs_no_setting(backend) -> None:
    f = SearchFilters(
        max_price=2000,
        attributes={"kind": "loose_diamond", "shape": "oval", "carat_from": "1", "carat_to": "1.5"},
    )
    got = await backend.search_products(SESSION, "", f, 3)
    assert got and all(p.price <= 2000 and p.attributes["shape"].lower() == "oval" for p in got)
    assert all("for_setting" not in p.attributes for p in got)


@pytest.mark.network
async def test_live_loose_search_without_a_shape(backend) -> None:
    f = SearchFilters(attributes={"kind": "loose_diamond"})
    assert await backend.search_products(SESSION, "", f, 3)
