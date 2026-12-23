"""Exact diamond filter values: GET /api/us/diamond/filter/loose."""

from __future__ import annotations

import re

from ..shared.values import reject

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
    raise reject(what, original, tuple(reversed(scale)))


def diamond_sort(value: str | None) -> str | None:
    if not value:
        return None
    if value not in DIAMOND_SORTS:
        raise reject("diamond sort", value, DIAMOND_SORTS)
    return DIAMOND_SORTS[value]
