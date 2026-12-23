"""Ring-setting search: fetch every page of the list, cache it, then filter and sort locally."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx
from shopping_agent.backend import NotOffered
from shopping_agent.types import Product, SearchFilters

from ..shared import values
from ..shared.client import FriendlyClient
from ..shared.env import MAX_PAGES, SETTINGS_CACHE_SECONDS
from ..shared.text import name_terms
from . import filters as fx
from .mappers import setting_to_product


class SettingsSearch:
    def __init__(self, client: FriendlyClient) -> None:
        self.client = client
        self._cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}

    async def all_settings(
        self, style: str | None, extra: dict[str, str] | None = None
    ) -> list[dict[str, Any]]:
        """Every setting matching the style and advanced filters (all pages), without the
        promo tiles the list mixes in.

        ``style`` and the values in ``extra`` (BandWidth, Profile, AccentSpread, AccentCarat)
        must already be the API's exact spellings (see filters.py): the list answers 422 to
        anything else.
        """
        params = {k: v for k, v in (extra or {}).items() if v}
        if style:
            params["Style"] = style
        key = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        cached = self._cache.get(key)
        if cached and time.monotonic() - cached[0] < SETTINGS_CACHE_SECONDS:
            return cached[1]
        get = self.client.get
        try:
            first = await get("/api/us/config/setting/list", Category="ring", page=1, **params)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 422:
                raise NotOffered(
                    f"The store's list refused these filters ({params}). Styles: "
                    + ", ".join(fx.STYLES)
                    + "; band_width: "
                    + ", ".join(fx.BAND_WIDTHS)
                    + "; profile: Low, High; accent_spread: 50, 75, 100; accent_carat: "
                    + ", ".join(fx.ACCENT_CARATS)
                ) from exc
            raise
        pages = [first]
        last = min(int(first.get("last_page") or 1), MAX_PAGES)
        if last > 1:
            pages += await asyncio.gather(
                *(
                    get("/api/us/config/setting/list", Category="ring", page=n, **params)
                    for n in range(2, last + 1)
                )
            )
        seen: set[int] = set()
        items: list[dict[str, Any]] = []
        for page in pages:
            for item in page["data"]:
                if "product_name" not in item or not item.get("metals"):
                    continue  # a promo tile (banner with a cta_url)
                if item["id"] in seen:
                    continue
                seen.add(item["id"])
                items.append(item)
        self._cache[key] = (time.monotonic(), items)
        return items

    async def search(
        self, query: str, attrs: dict[str, str], filters: SearchFilters | None, limit: int
    ) -> list[Product]:
        shape = values.shape(attrs.get("shape")) or ""
        items = await self.all_settings(
            fx.style(attrs.get("style")),
            {
                "BandWidth": values.one_of(attrs.get("band_width"), fx.BAND_WIDTHS, "band width"),
                "Profile": values.one_of(attrs.get("profile"), fx.PROFILES, "profile"),
                "AccentSpread": values.one_of(
                    str(attrs.get("accent_spread", "")).rstrip("%"), fx.ACCENT_SPREADS, "accent spread"
                ),
                "AccentCarat": values.one_of(attrs.get("accent_carat"), fx.ACCENT_CARATS, "accent carat"),
            },
        )
        terms = name_terms(query)
        if terms:  # a name in the query: keep products whose name has every name word
            named = [i for i in items if all(t in i["product_name"].lower() for t in terms)]
            items = named or items
        out: list[Product] = []
        for item in items:
            if shape and not item.get(shape):  # the setting's own compatibility flag
                continue
            product = setting_to_product(item)
            if filters and filters.max_price and product.price > filters.max_price:
                continue
            if filters and filters.min_price and product.price < filters.min_price:
                continue
            out.append(product)
        if filters and filters.sort == "price_asc":
            out.sort(key=lambda p: p.price)
        elif filters and filters.sort == "price_desc":
            out.sort(key=lambda p: -p.price)
        elif filters and filters.sort == "rating":
            out.sort(key=lambda p: -(p.rating or 0))
        return out[:limit]
