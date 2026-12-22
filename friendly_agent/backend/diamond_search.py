"""Loose-diamond search. Create-your-own-ring order is enforced here, not by the model: a
search needs the chosen setting's id, and a shape the setting does not take is refused."""

from __future__ import annotations

from shopping_agent.backend import NotOffered
from shopping_agent.types import Product, SearchFilters

from .. import filters as fx
from .client import FriendlyClient
from .mappers import diamond_to_product


async def search_diamonds(
    client: FriendlyClient, attrs: dict[str, str], filters: SearchFilters | None, limit: int
) -> list[Product]:
    setting_id = attrs.get("setting_id", "").removeprefix("setting:")
    if not setting_id:
        raise NotOffered(
            "Diamonds are searched through a chosen ring setting. Pick a setting "
            "first, then search with its setting_id."
        )
    setting = await client.get(f"/api/us/config/setting/ring/pdpbyid/{setting_id}")
    shape = fx.shape(attrs.get("shape")) or "round"
    fits_shapes = [x.lower() for x in setting.get("avail_shapes", [])]
    if shape not in fits_shapes:
        fits = ", ".join(fits_shapes) or "none"
        raise NotOffered(f"This setting does not take a {shape} diamond. It takes: {fits}.")
    # An explicit attributes.sort must be one we know; the framework's generic
    # filters.sort ("relevance", "rating", ...) is used only when it names a diamond sort.
    generic = filters.sort if filters and filters.sort in fx.DIAMOND_SORTS else None
    sort = fx.diamond_sort(attrs.get("sort") or generic)
    data = await client.get(
        "/api/us/diamond/filter/loose",
        module_type="cyo",
        Shape=shape.capitalize(),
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
        Report=fx.one_of(attrs.get("report"), fx.REPORTS, "report lab"),
        DiamondScore=fx.one_of(attrs.get("score"), fx.SCORES, "diamond score"),
        LWRatioFrom=attrs.get("ratio_from"),
        LWRatioTo=attrs.get("ratio_to"),
        Sort=sort,
    )
    stones = [x for x in data["data"] if "price" in x and "carat" in x]  # skip promo tiles
    return [diamond_to_product(s, setting_id) for s in stones[:limit]]
