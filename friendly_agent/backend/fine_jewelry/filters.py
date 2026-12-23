"""Exact fine-jewelry filter values: GET /api/us/config/shop/lister-cards.

Names differ from the ring APIs: the category is ``Style``, the diamond color ``FancyColor``.
A wrong value is a 422 or silently zero products, so each is normalised or refused here.
See FINE_JEWELRY_API.md.
"""

from __future__ import annotations

import re

from ..shared.values import reject

CATEGORIES = {
    "Tennis-bracelet": "tennis bracelets",
    "Full-eternity-ring": "eternity rings",
    "Couple-bands-ring": "couple rings",
    "Band-ring": "women's wedding rings",
    "Stud-earring": "stud earrings",
    "Tennis-necklace": "tennis necklaces",
    "Solitaire-necklace": "solitaire necklaces",
    "Hoop-earring": "hoop earrings",
    "Huggie-earring": "huggie earrings",
    "Anniversary-ring": "anniversary rings",
    "Five-stone": "five stone rings",
    "Seven-stone": "seven stone rings",
    "Toi-et-moi-ring": "toi et moi rings",
    "Fashion-bracelet": "fashion bracelets",
    "Fashion-earring": "fashion earrings",
    "Hues-ring": "hues rings",
    "Soiree-ring": "soiree rings",
    "Soiree-earring": "soiree earrings",
    "Roses-portraits-ring": "roses portraits rings",
    "Fashion-necklace": "fashion necklaces",
    "Openable-bangle": "openable bangle bracelets",
    "Initial-necklace": "initial necklaces",
    "Mens-ring": "men's rings",
}

# Broad words, and other names people use, -> category slugs.
GROUPS = {
    "earrings": ("Stud-earring", "Hoop-earring", "Huggie-earring", "Fashion-earring", "Soiree-earring"),
    "necklaces": ("Tennis-necklace", "Solitaire-necklace", "Fashion-necklace", "Initial-necklace"),
    "bracelets": ("Tennis-bracelet", "Fashion-bracelet", "Openable-bangle"),
    "rings": tuple(c for c in CATEGORIES if c.endswith("-ring") or c in ("Five-stone", "Seven-stone")),
    "wedding rings": ("Band-ring",),
    "bangles": ("Openable-bangle",),
}  # fmt: skip

SHAPES = (
    "Round", "Oval", "Cushion", "Emerald", "Pear", "Princess", "Heart", "Marquise",
    "Baguette", "Tapper", "Radiant", "Asscher",
)  # fmt: skip

COLORS = (
    "white_diamond", "black", "brown", "cherry_cognac", "ice_blue", "treated_yellow",
    "ocean_green", "purple", "royal_blue", "as_grown_yellow", "vivid_pink",
)  # fmt: skip
_COLOR_NAMES = {
    "white": "white_diamond", "colorless": "white_diamond", "lemon_yellow": "treated_yellow",
    "sunlit_yellow": "as_grown_yellow", "cherry": "cherry_cognac", "cognac": "cherry_cognac",
    "pink": "vivid_pink",
}  # fmt: skip

# ``Bestseller`` exists for ring settings but is a 422 here.
SORTS = {
    "featured": "Featured",
    "new_arrival": "NewArrival",
    "price_asc": "PriceLow",
    "price_desc": "PriceHigh",
}


def _key(text: str) -> str:
    """'Stud Earrings', 'stud-earring' -> 'stud earring'."""
    words = re.split(r"[^a-z0-9]+", text.lower().replace("'", "").replace("’", ""))
    return " ".join(w[:-1] if w.endswith("s") else w for w in words if w)


_CATEGORY_KEYS: dict[str, tuple[str, ...]] = {
    **{_key(slug): (slug,) for slug in CATEGORIES},
    **{_key(label): (slug,) for slug, label in CATEGORIES.items()},
    **{_key(word): slugs for word, slugs in GROUPS.items()},
}


def category(value: str | None) -> str | None:
    """'stud earrings', 'hoop earring, huggie earring', 'earrings' -> the API's comma list."""
    chosen: list[str] = []
    for part in (value or "").split(","):
        if not part.strip():
            continue
        slugs = _CATEGORY_KEYS.get(_key(part))
        if slugs is None:
            raise reject("jewelry category", part.strip(), [*GROUPS, *CATEGORIES.values()])
        chosen += [s for s in slugs if s not in chosen]
    return ",".join(chosen) or None


def shape(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    for name in SHAPES:
        if name.lower() == text.lower():
            return name
    raise reject("jewelry shape", value, SHAPES)


def color(value: str | None) -> str | None:
    chosen: list[str] = []
    for part in (value or "").split(","):
        name = re.sub(r"[\s-]+", "_", part.strip().lower()).removesuffix("_diamond")
        if not name:
            continue
        name = _COLOR_NAMES.get(name, name)
        if name not in COLORS:
            raise reject("jewelry diamond color", part.strip(), COLORS)
        chosen.append(name)
    return ",".join(chosen) or None


def metal(value: str | None) -> str | None:
    text = re.sub(r"[\s_-]+", "", (value or "").lower())
    if not text:
        return None
    if text in ("platinum", "pt"):
        return "Platinum"
    found = re.fullmatch(r"(10|14|18)(?:kt|k)(white|yellow|rose)(?:gold)?", text)
    if not found:
        raise reject(
            "metal", value, ["10/14/18 kt white, yellow or rose gold (give the karat)", "platinum"]
        )
    return f"{found[1]}Kt{found[2].title()}Gold"


def carat(value: str | None) -> str | None:
    text = re.sub(r"\s*(?:ct|carats?)\.?$", "", (value or "").strip().lower())
    if not text:
        return None
    if not re.fullmatch(r"[1-9]\d?", text):
        raise reject("total carat", value, ["a whole number such as 1, 2, 3 or 10"])
    return text


def sort(value: str | None) -> str | None:
    if not value:
        return None
    if value not in SORTS:
        raise reject("jewelry sort", value, SORTS)
    return SORTS[value]
