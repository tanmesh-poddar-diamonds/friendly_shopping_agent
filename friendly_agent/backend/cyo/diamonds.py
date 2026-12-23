"""CYO step 2. The order is enforced here, not by the model: the search needs the chosen
setting's id, and a shape the setting does not take is refused."""

from __future__ import annotations

from shopping_agent.backend import NotOffered
from shopping_agent.types import Product, SearchFilters

from ..loose_diamond.search import search_diamonds
from ..shared import values
from ..shared.client import FriendlyClient


async def search_setting_diamonds(
    client: FriendlyClient, attrs: dict[str, str], filters: SearchFilters | None, limit: int
) -> list[Product]:
    setting_id = attrs.get("setting_id", "").removeprefix("setting:")
    if not setting_id:
        raise NotOffered(
            "Diamonds for a ring are searched through its setting. Pick a setting first, then "
            "search with its setting_id. For a diamond on its own use kind=loose_diamond."
        )
    setting = await client.get(f"/api/us/config/setting/ring/pdpbyid/{setting_id}")
    shape = values.shape(attrs.get("shape")) or "round"
    fits_shapes = [x.lower() for x in setting.get("avail_shapes", [])]
    if shape not in fits_shapes:
        fits = ", ".join(fits_shapes) or "none"
        raise NotOffered(f"This setting does not take a {shape} diamond. It takes: {fits}.")
    stones = await search_diamonds(
        client, {**attrs, "module_type": "cyo"}, filters, limit, shape=shape
    )
    for stone in stones:
        stone.attributes["for_setting"] = f"setting:{setting_id}"
    return stones
