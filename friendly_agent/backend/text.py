"""Small text helpers for query matching and labels."""

from __future__ import annotations

import re
from typing import Any

# Words that describe a style, shape, metal or the product class rather than name one
# product; what is left of a query after removing them is matched against product names.
_GENERIC_WORDS = frozenset(
    """a an and or of in on for the with to me my show find want need ring rings setting settings
    lab grown diamond diamonds engagement style styles cheap cheapest best simple classic modern
    halo solitaire vintage three stone side hidden crest bezel round oval pear cushion heart
    marquise radiant princess asscher emerald gold white yellow rose platinum carat ct mm
    something one some under over around about total budget""".split()
)


def name_terms(query: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in _GENERIC_WORDS]


def metal_label(m: dict[str, Any]) -> str:
    return "platinum" if m.get("short_label") == "pt" else f"{m['short_label']} {m['icon']} gold"
