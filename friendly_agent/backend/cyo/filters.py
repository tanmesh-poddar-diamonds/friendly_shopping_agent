"""Exact ring-setting filter values: GET /api/us/config/setting/list."""

from __future__ import annotations

import re

from ..shared.values import reject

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

def style(value: str | None) -> str | None:
    """'Hidden Halo', 'hidden_halo', 'HIDDEN-HALO' -> 'hidden-halo'."""
    slug = re.sub(r"[\s_]+", "-", (value or "").strip().lower())
    if not slug:
        return None
    if slug not in STYLES:
        raise reject("style", value, STYLES)
    return slug
