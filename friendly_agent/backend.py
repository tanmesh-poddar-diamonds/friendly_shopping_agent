"""StorefrontBackend over the Friendly Diamonds public JSON APIs (read-only).

Two kinds of catalog item, told apart by ``filters.attributes["kind"]``:
  * ``setting``: a ring setting. Product id ``setting:<id>``.
  * ``diamond``: a loose lab-grown stone. Product id ``diamond:<id>``.

Create-your-own-ring order is enforced here, not by the model: a diamond search needs the
``setting_id`` of the chosen setting, and a shape the setting does not take is refused.
Cart, orders, and fulfillment are not wired yet (switched off in config.py).
"""

from __future__ import annotations

import asyncio
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from shopping_agent.backend import NotOffered, StorefrontBackend

from . import filters as fx
from shopping_agent.types import (
    Cart,
    FulfillmentOption,
    Order,
    Policy,
    Product,
    ProductDetails,
    SearchFilters,
    ShoppingSessionContext,
    UserPreferences,
)

load_dotenv(Path(__file__).parent.parent / ".env", override=False)


def resolve_base_url() -> str:
    """The catalog API host: ``FD_BASE_URL``, else the site's own ``PROXY`` value, else the
    public site. A bare host gets ``https://``."""
    raw = os.environ.get("FD_BASE_URL") or os.environ.get("PROXY") or "https://friendlydiamonds.com"
    raw = raw.strip().rstrip("/")
    raw = raw.removesuffix("/**").removesuffix("/*").rstrip("/")  # a Nitro route wildcard
    return raw if "://" in raw else f"https://{raw}"


def auth_headers() -> dict[str, str]:
    """The headers the site's own proxy adds (nuxt proxy config): ``fd-api-key`` always,
    ``fd-api-office-key`` when set. Values come from the environment, never from code."""
    headers = {"fd-api-key": os.environ.get("FD_API_KEY", "")}
    office = os.environ.get("FD_API_OFFICE_KEY")
    if office and office != "false":
        headers["fd-api-office-key"] = office
    return headers


# Exact filter names and values live in filters.py (and FILTERS.md); never hand-write one here.


MAX_PAGES = 30  # the whole ring list is 19 pages of 12
SETTINGS_CACHE_SECONDS = 300

# Words that describe a style, shape, metal or the product class rather than name one
# product; what is left of a query after removing them is matched against product names.
_GENERIC_WORDS = frozenset(
    """a an and or of in on for the with to me my show find want need ring rings setting settings
    lab grown diamond diamonds engagement style styles cheap cheapest best simple classic modern
    halo solitaire vintage three stone side hidden crest bezel round oval pear cushion heart
    marquise radiant princess asscher emerald gold white yellow rose platinum carat ct mm
    something one some under over around about total budget""".split()
)

def _name_terms(query: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in _GENERIC_WORDS]


def _metal_label(m: dict[str, Any]) -> str:
    return "platinum" if m.get("short_label") == "pt" else f"{m['short_label']} {m['icon']} gold"


class FriendlyBackend(StorefrontBackend):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.base_url = resolve_base_url()
        self._settings_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._slots = asyncio.Semaphore(4)  # the backend drops connections under a burst
        self.http = client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=30,
            headers={
                "Accept": "application/json",
                "User-Agent": "friendly-agent/0.1",
                **auth_headers(),
            },
        )

    def _path(self, path: str) -> str:
        # The site's proxy maps /api/... onto PROXY; when PROXY already ends in /api the
        # prefix must not be doubled.
        if self.base_url.endswith("/api") and path.startswith("/api/"):
            return path[len("/api") :]
        return path

    async def _get(self, path: str, **params: Any) -> Any:
        clean = {k: v for k, v in params.items() if v not in (None, "")}
        resp: httpx.Response | None = None
        for attempt in range(3):
            try:
                async with self._slots:
                    resp = await self.http.get(self._path(path), params=clean)
            except (httpx.TimeoutException, httpx.TransportError):
                if attempt == 2:
                    raise
            else:
                if resp.status_code not in (502, 503, 504) or attempt == 2:
                    break
            await asyncio.sleep(0.5 * (attempt + 1))
        assert resp is not None
        resp.raise_for_status()
        body = resp.json()
        if not body.get("success", True):
            raise RuntimeError(f"{path}: {body.get('message')}")
        return body["data"]

    # -- Catalog ---------------------------------------------------------------

    async def search_products(
        self,
        session: ShoppingSessionContext,
        query: str,
        filters: SearchFilters | None = None,
        limit: int = 8,
    ) -> list[Product]:
        attrs = dict(filters.attributes) if filters else {}
        if attrs.get("kind", "setting") == "diamond":
            return await self._search_diamonds(attrs, filters, limit)
        return await self._search_settings(query, attrs, filters, limit)

    async def _all_settings(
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
        cached = self._settings_cache.get(key)
        if cached and time.monotonic() - cached[0] < SETTINGS_CACHE_SECONDS:
            return cached[1]
        try:
            first = await self._get(
                "/api/us/config/setting/list", Category="ring", page=1, **params
            )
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
                    self._get("/api/us/config/setting/list", Category="ring", page=n, **params)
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
        self._settings_cache[key] = (time.monotonic(), items)
        return items

    async def _search_settings(
        self, query: str, attrs: dict[str, str], filters: SearchFilters | None, limit: int
    ) -> list[Product]:
        shape = fx.shape(attrs.get("shape")) or ""
        items = await self._all_settings(
            fx.style(attrs.get("style")),
            {
                "BandWidth": fx.one_of(attrs.get("band_width"), fx.BAND_WIDTHS, "band width"),
                "Profile": fx.one_of(attrs.get("profile"), fx.PROFILES, "profile"),
                "AccentSpread": fx.one_of(
                    str(attrs.get("accent_spread", "")).rstrip("%"), fx.ACCENT_SPREADS, "accent spread"
                ),
                "AccentCarat": fx.one_of(attrs.get("accent_carat"), fx.ACCENT_CARATS, "accent carat"),
            },
        )
        terms = _name_terms(query)
        if terms:  # a name in the query: keep products whose name has every name word
            named = [i for i in items if all(t in i["product_name"].lower() for t in terms)]
            items = named or items
        out: list[Product] = []
        for item in items:
            if shape and not item.get(shape):  # the setting's own compatibility flag
                continue
            product = self._setting_to_product(item)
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

    async def _search_diamonds(
        self, attrs: dict[str, str], filters: SearchFilters | None, limit: int
    ) -> list[Product]:
        setting_id = attrs.get("setting_id", "").removeprefix("setting:")
        if not setting_id:
            raise NotOffered(
                "Diamonds are searched through a chosen ring setting. Pick a setting "
                "first, then search with its setting_id."
            )
        setting = await self._get(f"/api/us/config/setting/ring/pdpbyid/{setting_id}")
        shape = fx.shape(attrs.get("shape")) or "round"
        fits_shapes = [x.lower() for x in setting.get("avail_shapes", [])]
        if shape not in fits_shapes:
            fits = ", ".join(fits_shapes) or "none"
            raise NotOffered(f"This setting does not take a {shape} diamond. It takes: {fits}.")
        # An explicit attributes.sort must be one we know; the framework's generic
        # filters.sort ("relevance", "rating", ...) is used only when it names a diamond sort.
        generic = filters.sort if filters and filters.sort in fx.DIAMOND_SORTS else None
        sort = fx.diamond_sort(attrs.get("sort") or generic)
        data = await self._get(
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
        return [self._diamond_to_product(s, setting_id) for s in stones[:limit]]

    async def get_product_details(
        self, session: ShoppingSessionContext, product_id: str
    ) -> ProductDetails | None:
        kind, _, raw_id = product_id.partition(":")
        if kind == "setting":
            try:
                item = await self._get(f"/api/us/config/setting/ring/pdpbyid/{raw_id}")
            except httpx.HTTPStatusError:
                return None
            return self._detail_to_product(item)
        # TODO: the diamond detail endpoint is not identified yet; stones are read from
        # search results, which carry every field the model needs.
        return None

    # -- Mapping ---------------------------------------------------------------

    @staticmethod
    def _selected_metal(item: dict[str, Any]) -> dict[str, Any]:
        metals = item.get("metals") or []
        return next((m for m in metals if m.get("selected")), metals[0] if metals else {})

    def _setting_to_product(self, item: dict[str, Any]) -> Product:
        metal = self._selected_metal(item)
        rating = float(item["reviews_avg_rating"]) if item.get("reviews_avg_rating") else None
        metals = [
            f"{_metal_label(m)} ${float(m['price']):,.0f}" for m in item.get("metals", [])
        ]
        return Product(
            product_id=f"setting:{item['id']}",
            title=item["product_name"],
            price=float(metal.get("price", 0)),
            category="ring setting",
            image_url=(metal.get("images") or {}).get("front"),
            rating=rating,
            review_count=item.get("reviews_count"),
            labels=["lab-grown"] + (["has accent stones"] if item.get("has_accent_stones") else []),
            attributes={
                "style": str(item.get("sub_type")),
                "fits_shapes": ", ".join(s for s in fx.SHAPES if item.get(s)),
                "price_by_metal": "; ".join(metals),
                "price_note": "setting only, without the center diamond",
            },
        )

    def _detail_to_product(self, item: dict[str, Any]) -> ProductDetails:
        """The detail endpoint returns one metal's record plus the setting's specs."""
        specs = {
            k.replace("_", " "): str(v)
            for k, v in (item.get("setting_specs") or {}).items()
            if v not in (None, "") and k not in ("description", "hashtags")
        }
        metals = [v["label"] for v in item.get("variants", []) if v.get("availability")]
        rating = float(item["reviews_avg_rating"]) if item.get("reviews_avg_rating") else None
        return ProductDetails(
            product_id=f"setting:{item['id']}",
            title=item["product_name"],
            price=float(item["price"]),
            category="ring setting",
            rating=rating,
            review_count=item.get("reviews_count"),
            labels=["lab-grown"],
            attributes={
                "style": str(item.get("sub_type")),
                "fits_shapes": ", ".join(x.lower() for x in item.get("avail_shapes", [])),
                "metals_available": "; ".join(metals),
                "price_shown_for": str(item.get("label")),
                "price_note": "setting only, without the center diamond; other metals differ",
            },
            long_description=item.get("description"),
            specs=specs,
        )

    def _diamond_to_product(self, s: dict[str, Any], setting_id: str) -> Product:
        return Product(
            product_id=f"diamond:{s['id']}",
            title=s["title"],
            price=float(s["price"]),
            category="loose diamond",
            image_url=s.get("thumb_image") or s.get("image"),
            labels=["lab-grown"] + (["best value"] if s.get("is_best_value") else []),
            attributes={
                "for_setting": f"setting:{setting_id}",
                "shape": str(s.get("shape")),
                "carat": str(s.get("carat")),
                "color": str(s.get("color", "")).upper(),
                "clarity": str(s.get("clarity")),
                "cut": str(s.get("cut_grade")),
                "certificate_lab": str(s.get("report")),
                "certificate_no": str(s.get("certificate_no")),
                "growth_process": str(s.get("growth_process")),
                "fluorescence": str(s.get("fluorescence")),
                "lw_ratio": str(s.get("lw_ratio")),
            },
        )

    # -- Not wired yet (switched off in config.py) -----------------------------

    async def get_cart(self, session: ShoppingSessionContext) -> Cart:
        return Cart()

    async def add_to_cart(self, session: ShoppingSessionContext, product_id: str, quantity: int):
        raise NotImplementedError("TODO: wire the Laravel cart API")

    async def update_cart_item(
        self, session: ShoppingSessionContext, product_id: str, quantity: int
    ):
        raise NotImplementedError("TODO: wire the Laravel cart API")

    async def remove_from_cart(self, session: ShoppingSessionContext, product_id: str):
        raise NotImplementedError("TODO: wire the Laravel cart API")

    async def get_preferences(self, session: ShoppingSessionContext) -> UserPreferences:
        # TODO: bind a real principal once authentication exists.
        return UserPreferences(user_id=session.user_id)

    async def get_orders(self, session: ShoppingSessionContext, limit: int = 5) -> list[Order]:
        raise NotImplementedError("TODO: wire the Laravel orders API")

    async def get_order(self, session: ShoppingSessionContext, order_id: str) -> Order | None:
        raise NotImplementedError("TODO: wire the Laravel orders API")

    async def search_policies(self, session: ShoppingSessionContext, query: str) -> list[Policy]:
        raise NotImplementedError("TODO: serve returns, shipping, and certificate policy text")

    async def get_fulfillment_options(
        self, session: ShoppingSessionContext, product_ids: list[str]
    ) -> list[FulfillmentOption]:
        raise NotImplementedError("TODO: wire shipping estimates")
