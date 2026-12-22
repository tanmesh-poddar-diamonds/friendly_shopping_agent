"""The exact filter names and values the Friendly Diamonds API accepts.

Every value here was read from the live site (its filter panels, its ``min-max`` endpoint and
the requests its pages make) and then tried against the API. The API is strict and fails
quietly: a style with a space is a 422, ``Shape=round`` (lower case) returns zero stones,
``Cut=G`` matches nothing, and an unknown ``Sort`` is ignored. So every value the model
supplies goes through the functions below, which accept the spellings a person or the model
would use ("hidden halo", "d-f", "Very Good") and either return the exact value or raise
``NotOffered`` naming the valid ones.

``tests/test_filter_contract.py`` checks this module against the live site, so a change on
the site shows up as a failing test instead of a confusing answer. ``FILTERS.md`` is the
same vocabulary for people.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from shopping_agent.backend import NotOffered

# -- Shared -----------------------------------------------------------------------------

# The ten shapes. Settings flag them lower case (item["round"]); the diamond list wants the
# first letter capital (Shape=Round) and returns nothing for "round".
SHAPES = (
    "round", "oval", "pear", "cushion", "heart",
    "marquise", "radiant", "princess", "asscher", "emerald",
)  # fmt: skip

# -- Ring settings: GET /api/us/config/setting/list ---------------------------------------

# ``Style`` takes the hyphenated slug (any other spelling is a 422). Crest, Twisted and Bezel
# exist on the site and in the API even though the first page of the list shows only six.
STYLES = (
    "solitaire", "halo", "side-stone", "three-stone", "vintage",
    "hidden-halo", "crest", "twisted", "bezel",
)  # fmt: skip

BAND_WIDTHS = ("1.5mm-2mm", "2mm-3mm", "3mm-4mm", "Above-4mm")  # BandWidth
PROFILES = ("Low", "High")  # Profile
ACCENT_SPREADS = ("50", "75", "100")  # AccentSpread, percent; not for solitaires
ACCENT_CARATS = ("Under-0.5ct", "0.5ct-1ct", "1ct-1.5ct", "1.5ct-2ct")  # AccentCarat

# Metal spellings of the site's own links (Metal=14KtRoseGold). The parameter only chooses
# which metal a card shows; it never removes a setting, so the backend does not send it.
METALS = tuple(f"{k}Kt{c}Gold" for k in (10, 14, 18) for c in ("White", "Yellow", "Rose")) + (
    "Platinum",
)

# -- Loose diamonds: GET /api/us/diamond/filter/loose -------------------------------------

# Scales run from worst to best, as the site's sliders do. All grade values are UPPER case.
COLORS = ("M", "L", "K", "J", "I", "H", "G", "F", "E", "D")
CLARITIES = ("I1", "SI2", "SI1", "VS2", "VS1", "VVS2", "VVS1", "IF", "FL")
CUTS = ("FR", "GD", "VG", "EX", "ID")  # fair, good, very good, excellent, ideal
POLISHES = ("FR", "GD", "VG", "EX")
SYMMETRIES = ("FR", "GD", "VG", "EX", "ID")
REPORTS = ("IGI", "GIA", "GCAL")  # Report
SCORES = ("Exceptional", "Signature", "Premium", "Good")  # DiamondScore: 90+, 80+, 70+, 60+

# What the model may write for a cut or other grade, and the code the API wants.
_NAMED_GRADES = {
    "FAIR": "FR", "GOOD": "GD", "G": "GD", "VERYGOOD": "VG",
    "EXCELLENT": "EX", "IDEAL": "ID",
}  # fmt: skip

# The ``sort`` words the agent uses, and the ``Sort`` values the API takes. The site also
# lists CutHigh and CutLow, but the API answers those with a 500, so they are left out.
DIAMOND_SORTS = {
    "best_value": "BestValue",
    "price_asc": "PriceLow",
    "price_desc": "PriceHigh",
    "carat_asc": "CaratLow",
    "carat_desc": "CaratHigh",
    "color_desc": "ColorHigh",  # colorless first
    "color_asc": "ColorLow",
    "clarity_desc": "ClarityHigh",  # flawless first
    "clarity_asc": "ClarityLow",
    "score_desc": "ScoreHigh",
    "score_asc": "ScoreLow",
}

# The site's defaults for the create-your-own flow (D to J, FL to SI2, good cut or better).
DEFAULT_COLOR = "D,E,F,G,H,I,J"
DEFAULT_CLARITY = "FL,IF,VVS1,VVS2,VS1,VS2,SI1,SI2"
DEFAULT_CUT = "ID,EX,VG,GD"


# -- Normalising ------------------------------------------------------------------------


def _reject(what: str, value: object, allowed: Iterable[str]) -> NotOffered:
    return NotOffered(f"'{value}' is not a valid {what}. Valid: {', '.join(allowed)}.")


def shape(value: str | None) -> str | None:
    """'Oval', 'oval ' -> 'oval'. None stays None."""
    text = (value or "").strip().lower()
    if not text:
        return None
    if text not in SHAPES:
        raise _reject("shape", value, SHAPES)
    return text


def style(value: str | None) -> str | None:
    """'Hidden Halo', 'hidden_halo', 'HIDDEN-HALO' -> 'hidden-halo'."""
    slug = re.sub(r"[\s_]+", "-", (value or "").strip().lower())
    if not slug:
        return None
    if slug not in STYLES:
        raise _reject("style", value, STYLES)
    return slug


def one_of(value: str | None, allowed: tuple[str, ...], what: str) -> str | None:
    """Match without regard to case; return the exact spelling the API wants."""
    text = (value or "").strip()
    if not text:
        return None
    by_lower = {a.lower(): a for a in allowed}
    exact = by_lower.get(text.lower().replace(" ", "-"))
    if exact is None:
        raise _reject(what, value, allowed)
    return exact


def grades(value: str | None, scale: tuple[str, ...], what: str) -> str | None:
    """A grade list or range -> the API's comma list, best grade first.

    'D-F', 'd to f', 'D,E,F' and 'D E F' all give 'D,E,F'. For cuts the names work too:
    'Ideal, Very Good' -> 'ID,VG'. Anything else raises NotOffered with the valid grades.
    """
    text = (value or "").strip().upper()
    if not text:
        return None
    text = text.replace("VERY GOOD", "VERYGOOD")
    text = re.sub(r"\s*(?:-|\bTO\b)\s*", "-", text)  # 'D to F', 'D - F' -> 'D-F'
    chosen: set[str] = set()
    for token in re.split(r"[,/;&\s]+|\bAND\b", text):
        if token.strip():
            chosen |= _expand(token.strip(), scale, what, value)
    return ",".join(g for g in reversed(scale) if g in chosen)


def _expand(token: str, scale: tuple[str, ...], what: str, original: object) -> set[str]:
    named = _NAMED_GRADES.get(token)
    if named and named in scale and token not in scale:
        return {named}
    if token in scale:
        return {token}
    if "-" in token:
        low, _, high = token.partition("-")
        low, high = _NAMED_GRADES.get(low, low), _NAMED_GRADES.get(high, high)
        if low in scale and high in scale:
            a, b = sorted((scale.index(low), scale.index(high)))
            return set(scale[a : b + 1])
    raise _reject(what, original, tuple(reversed(scale)))


def diamond_sort(value: str | None) -> str | None:
    if not value:
        return None
    if value not in DIAMOND_SORTS:
        raise _reject("diamond sort", value, DIAMOND_SORTS)
    return DIAMOND_SORTS[value]
