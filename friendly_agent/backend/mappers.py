"""Pure functions that turn catalog API records into Product / ProductDetails."""

from __future__ import annotations

from typing import Any

from shopping_agent.types import Product, ProductDetails

from .. import filters as fx
from .text import metal_label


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
            "fits_shapes": ", ".join(s for s in fx.SHAPES if item.get(s)),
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


def diamond_to_product(s: dict[str, Any], setting_id: str) -> Product:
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
