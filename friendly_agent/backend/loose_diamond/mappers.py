"""Diamond API records -> Product."""

from __future__ import annotations

from typing import Any

from shopping_agent.types import Product


def diamond_to_product(s: dict[str, Any]) -> Product:
    return Product(
        product_id=f"diamond:{s['id']}",
        title=s["title"],
        price=float(s["price"]),
        category="loose diamond",
        image_url=s.get("thumb_image") or s.get("image"),
        labels=["lab-grown"] + (["best value"] if s.get("is_best_value") else []),
        attributes={
            "shape": str(s.get("shape")),
            "carat": f"{s.get('carat')} ct",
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
