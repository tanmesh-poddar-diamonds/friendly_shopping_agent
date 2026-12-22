"""StorefrontBackend over the Friendly Diamonds public JSON APIs (read-only).

Two kinds of catalog item, told apart by ``filters.attributes["kind"]``:
  * ``setting``: a ring setting. Product id ``setting:<id>``.
  * ``diamond``: a loose lab-grown stone. Product id ``diamond:<id>``.

Create-your-own-ring order is enforced in diamond_search.py, not by the model.
Cart, orders, and fulfillment are not wired yet (stubs.py, switched off in config.py).
"""

from __future__ import annotations

import httpx
from shopping_agent.backend import StorefrontBackend
from shopping_agent.types import (
    Product,
    ProductDetails,
    SearchFilters,
    ShoppingSessionContext,
)

from .client import FriendlyClient
from .diamond_search import search_diamonds
from .mappers import detail_to_product
from .settings_search import SettingsSearch
from .stubs import NotWiredMixin


class FriendlyBackend(NotWiredMixin, StorefrontBackend):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.client = FriendlyClient(client)
        self.base_url = self.client.base_url
        self.http = self.client.http
        self._settings = SettingsSearch(self.client)

    async def search_products(
        self,
        session: ShoppingSessionContext,
        query: str,
        filters: SearchFilters | None = None,
        limit: int = 8,
    ) -> list[Product]:
        attrs = dict(filters.attributes) if filters else {}
        if attrs.get("kind", "setting") == "diamond":
            return await search_diamonds(self.client, attrs, filters, limit)
        return await self._settings.search(query, attrs, filters, limit)

    async def get_product_details(
        self, session: ShoppingSessionContext, product_id: str
    ) -> ProductDetails | None:
        kind, _, raw_id = product_id.partition(":")
        if kind == "setting":
            try:
                item = await self.client.get(f"/api/us/config/setting/ring/pdpbyid/{raw_id}")
            except httpx.HTTPStatusError:
                return None
            return detail_to_product(item)
        # TODO: the diamond detail endpoint is not identified yet; stones are read from
        # search results, which carry every field the model needs.
        return None
