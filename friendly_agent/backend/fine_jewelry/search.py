"""Fine-jewelry search and details.

The list API filters and pages (12 a page). Two things are done here instead: finding a
product by name (the API has no name search) and price high-to-low (the API's PriceHigh
order is not sorted by price). Both read every page of the filtered list.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

import httpx
from shopping_agent.types import Product, ProductDetails, SearchFilters

from ..shared.client import FriendlyClient
from ..shared.env import SETTINGS_CACHE_SECONDS
from . import filters as fx
from .mappers import card_to_product, detail_to_product

LIST = "/api/us/config/shop/lister-cards"
DETAIL = "/api/us/config/shop/detail"
PAGE_SIZE = 12
_ID = re.compile(r"([a-z0-9-]+)(?:~([a-z0-9-]+))?")


class JewelrySearch:
    def __init__(self, client: FriendlyClient) -> None:
        self.client = client
        self._lists: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._seen: dict[str, Product] = {}  # what search returned, for details

    async def _cards(self, params: dict[str, Any], pages: int | None) -> list[dict[str, Any]]:
        """The first ``pages`` pages of the filtered list, or all of them for None."""
        first = await self.client.get(LIST, page=1, **params)
        last = int(first.get("last_page") or 1)
        last = last if pages is None else min(last, pages)
        rest = await asyncio.gather(
            *(self.client.get(LIST, page=n, **params) for n in range(2, last + 1))
        )
        return [c for p in [first, *rest] for c in p["data"] if "sale_price" in c]

    async def _all_cards(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        key = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if v is not None)
        cached = self._lists.get(key)
        if cached and time.monotonic() - cached[0] < SETTINGS_CACHE_SECONDS:
            return cached[1]
        cards = await self._cards(params, None)
        self._lists[key] = (time.monotonic(), cards)
        return cards

    async def search(
        self, attrs: dict[str, str], filters: SearchFilters | None, limit: int
    ) -> list[Product]:
        generic = filters.sort if filters and filters.sort in fx.SORTS else None
        sort = fx.sort(attrs.get("sort") or generic)
        params = {
            "Style": fx.category(attrs.get("category")),
            "Shape": fx.shape(attrs.get("shape")),
            "FancyColor": fx.color(attrs.get("color")),
            "Metal": fx.metal(attrs.get("metal")),
            "Carat": fx.carat(attrs.get("carat")),
            "PriceFrom": filters.min_price if filters else None,
            "PriceTo": filters.max_price if filters else None,
            "Sort": sort,
        }
        words = re.findall(r"[a-z0-9]+", attrs.get("name", "").lower())
        if words or sort == "PriceHigh":
            cards = await self._all_cards(params)
        else:
            cards = await self._cards(params, -(-limit // PAGE_SIZE))
        if words:
            cards = [c for c in cards if all(w in c["name"].lower() for w in words)]
        if sort == "PriceHigh":
            cards = sorted(cards, key=lambda c: -c["sale_price"])
        out: dict[str, Product] = {}
        for card in cards:
            product = card_to_product(card)
            out.setdefault(product.product_id, product)
            if len(out) >= limit:
                break
        self._seen.update(out)
        return list(out.values())

    async def details(self, pid: str) -> ProductDetails | None:
        found = _ID.fullmatch(pid.removeprefix("jewelry:"))
        if not found:
            return None
        slug, variant = found.groups()
        try:
            item = await self.client.get(f"{DETAIL}/{slug}", variant=variant)
        except httpx.HTTPStatusError:
            return None
        card = self._seen.get(pid)
        if card is None and (item.get("selected_stone") or {}).get("fancy_color"):
            return None  # the detail price is wrong for colored pieces; search first
        try:
            description = (await self.client.get(f"{DETAIL}/description/{slug}")).get("long_desc")
        except httpx.HTTPError:
            description = None
        return detail_to_product(pid, item, description, card)
