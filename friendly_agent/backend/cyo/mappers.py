"""Ring-setting API records -> Product / ProductDetails."""

from __future__ import annotations

from typing import Any

from shopping_agent.types import Product, ProductDetails

from ..shared import values
from ..shared.text import metal_label


def selected_metal(item: dict[str, Any]) -> dict[str, Any]:
    metals = item.get("metals") or []
    return next((m for m in metals if m.get("selected")), metals[0] if metals else {})


def setting_to_product(item: dict[str, Any]) -> Product:
    metal = selected_metal(item)
    rating = float(item["reviews_avg_rating"]) if item.get("reviews_avg_rating") else None
    metals = [f"{metal_label(m)} ${float(m['price']):,.0f}" for m in item.get("metals", [])]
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
            "fits_shapes": ", ".join(s for s in values.SHAPES if item.get(s)),
            "price_by_metal": "; ".join(metals),
            "price_note": "setting only, without the center diamond",
        },
    )


def detail_to_product(item: dict[str, Any]) -> ProductDetails:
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
