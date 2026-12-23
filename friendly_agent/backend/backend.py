"""StorefrontBackend over the Friendly Diamonds public JSON APIs (read-only).

This file only decides which flow handles a request, from ``filters.attributes["kind"]``
and the product id:

  kind            product id        code
  setting         setting:<id>      cyo/            ring settings (create your own, step 1)
  diamond         diamond:<id>      cyo/            diamonds for a chosen setting (step 2)
  loose_diamond   diamond:<id>      loose_diamond/  diamonds on their own
  jewelry         jewelry:<slug>    fine_jewelry/   finished pieces

Code used by all of them is in shared/. Cart, orders, and fulfillment are not wired yet
(shared/stubs.py, switched off in config.py).
"""

from __future__ import annotations

import httpx
from shopping_agent.backend import NotOffered, StorefrontBackend
from shopping_agent.types import (
    Product,
    ProductDetails,
    SearchFilters,
    ShoppingSessionContext,
)

from .cyo.diamonds import search_setting_diamonds
from .cyo.mappers import detail_to_product
from .cyo.settings import SettingsSearch
from .fine_jewelry.search import JewelrySearch
from .loose_diamond.search import search_diamonds
from .shared.client import FriendlyClient
from .shared.stubs import NotWiredMixin


class FriendlyBackend(NotWiredMixin, StorefrontBackend):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.client = FriendlyClient(client)
        self.base_url = self.client.base_url
        self.http = self.client.http
        self._settings = SettingsSearch(self.client)
        self._jewelry = JewelrySearch(self.client)

    async def search_products(
        self,
        session: ShoppingSessionContext,
        query: str,
        filters: SearchFilters | None = None,
        limit: int = 8,
    ) -> list[Product]:
        attrs = dict(filters.attributes) if filters else {}
        kind = attrs.get("kind", "setting")
        attrs.pop("module_type", None)  # set by the flow, never by the model
        if kind == "diamond":
            return await search_setting_diamonds(self.client, attrs, filters, limit)
        if kind == "loose_diamond":
            return await search_diamonds(self.client, attrs, filters, limit)
        if kind == "jewelry":
            return await self._jewelry.search(attrs, filters, limit)
        if kind != "setting":
            raise NotOffered(
                f"'{kind}' is not a kind. Use setting, diamond, loose_diamond or jewelry."
            )
        return await self._settings.search(query, attrs, filters, limit)

    async def get_product_details(
        self, session: ShoppingSessionContext, product_id: str
    ) -> ProductDetails | None:
        kind, _, raw_id = product_id.partition(":")
        if kind == "jewelry":
            return await self._jewelry.details(product_id)
        if kind == "setting":
            try:
                item = await self.client.get(f"/api/us/config/setting/ring/pdpbyid/{raw_id}")
            except httpx.HTTPStatusError:
                return None
            return detail_to_product(item)
        # TODO: the diamond detail endpoint is not identified yet; stones are read from
        # search results, which carry every field the model needs.
        return None
