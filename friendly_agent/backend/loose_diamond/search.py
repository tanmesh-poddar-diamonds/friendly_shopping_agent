"""Loose-diamond search. Used on its own, and by CYO for the diamond step."""

from __future__ import annotations

from shopping_agent.types import Product, SearchFilters

from ..shared import values
from ..shared.client import FriendlyClient
from . import filters as fx
from .mappers import diamond_to_product


async def search_diamonds(
    client: FriendlyClient,
    attrs: dict[str, str],
    filters: SearchFilters | None,
    limit: int,
    shape: str | None = None,
) -> list[Product]:
    """``shape`` is already normalised; without it (and without attrs) all shapes are searched."""
    shape = shape or values.shape(attrs.get("shape"))
    # An explicit attributes.sort must be one we know; the framework's generic
    # filters.sort ("relevance", "rating", ...) is used only when it names a diamond sort.
    generic = filters.sort if filters and filters.sort in fx.DIAMOND_SORTS else None
    sort = fx.diamond_sort(attrs.get("sort") or generic)
    data = await client.get(
        "/api/us/diamond/filter/loose",
        module_type=attrs.get("module_type"),
        Shape=shape.capitalize() if shape else None,
        page=attrs.get("page", "1"),
        CaratFrom=attrs.get("carat_from"),
        CaratTo=attrs.get("carat_to"),
        PriceFrom=filters.min_price if filters else None,
        PriceTo=filters.max_price if filters else None,
        Color=fx.grades(attrs.get("color"), fx.COLORS, "color") or fx.DEFAULT_COLOR,
        Clarity=fx.grades(attrs.get("clarity"), fx.CLARITIES, "clarity") or fx.DEFAULT_CLARITY,
        Cut=fx.grades(attrs.get("cut"), fx.CUTS, "cut") or fx.DEFAULT_CUT,
        Polish=fx.grades(attrs.get("polish"), fx.POLISHES, "polish"),
        Symmetry=fx.grades(attrs.get("symmetry"), fx.SYMMETRIES, "symmetry"),
        Report=values.one_of(attrs.get("report"), fx.REPORTS, "report lab"),
        DiamondScore=values.one_of(attrs.get("score"), fx.SCORES, "diamond score"),
        LWRatioFrom=attrs.get("ratio_from"),
        LWRatioTo=attrs.get("ratio_to"),
        Sort=sort,
    )
    stones = [x for x in data["data"] if "price" in x and "carat" in x]  # skip promo tiles
    return [diamond_to_product(s) for s in stones[:limit]]
