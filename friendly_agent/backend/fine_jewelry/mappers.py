"""Fine-jewelry API records -> Product / ProductDetails.

Product id: ``jewelry:<slug>`` or ``jewelry:<slug>~<variant>``; the slug names the piece and
its diamond color, the variant its metal and carat.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, urlsplit

from shopping_agent.types import Product, ProductDetails

PRICE_NOTE = "price is for the metal and carat shown, after the current sale; others differ"


def product_id(path: str) -> str:
    url = urlsplit(path)
    slug = url.path.rstrip("/").rsplit("/", 1)[-1]
    variant = parse_qs(url.query).get("variant", [""])[0]
    return f"jewelry:{slug}~{variant}" if variant else f"jewelry:{slug}"


def _category(path: str) -> str:
    parts = urlsplit(path).path.strip("/").split("/")
    return parts[0].replace("-", " ") if len(parts) > 1 else "fine jewelry"


def card_to_product(card: dict[str, Any]) -> Product:
    selected = card["default_selection"]
    color = str(selected.get("color_label") or "white diamond")
    if selected.get("color_key") == "treated_yellow":
        color += " (treated color)"
    rating = card.get("reviews_avg_rating")
    return Product(
        product_id=product_id(selected["path"]),
        title=card["name"],
        price=float(card["sale_price"]),
        category=_category(selected["path"]),
        image_url=card.get("image_url"),
        rating=float(rating) if rating else None,
        review_count=card.get("reviews_count"),
        labels=["lab-grown"],
        attributes={
            "metal": str((card.get("metal_context") or {}).get("label")),
            "total_carat": f"{selected.get('carat_weight')} ct",
            "diamond_color": color,
            "carat_options": ", ".join(str(o["label"]) for o in card.get("carat_options") or []),
            "metal_options": ", ".join(o["label"] for o in card.get("metal_options") or []),
            "price_note": PRICE_NOTE,
        },
    )


def detail_to_product(
    pid: str, item: dict[str, Any], description: str | None, card: Product | None
) -> ProductDetails:
    """``card`` is the search result for the same id. Its price wins: for colored diamonds
    the detail endpoint returns the white-diamond price."""
    metals = [m["label"] for m in item.get("metals") or [] if m.get("availability")]
    attributes = dict(card.attributes) if card else {
        "metal": str(item.get("metal_label")),
        "total_carat": str(item.get("lot_weight")),
        "price_note": PRICE_NOTE,
    }  # fmt: skip
    attributes["metals_available"] = "; ".join(metals)
    return ProductDetails(
        product_id=pid,
        title=card.title if card else item["product_name"],
        price=card.price if card else float(item["price"]),
        category=card.category if card else str(item.get("sub_type", "fine jewelry")).replace("-", " "),
        image_url=card.image_url if card else None,
        rating=card.rating if card else None,
        review_count=card.review_count if card else item.get("reviews_count"),
        labels=["lab-grown"],
        attributes=attributes,
        long_description=description,
    )
