"""Value checking shared by the three flows. The API fails quietly on a wrong spelling, so
every value the model supplies is normalised here or refused with the valid ones."""

from __future__ import annotations

from collections.abc import Iterable

from shopping_agent.backend import NotOffered

# The ten shapes. Settings flag them lower case (item["round"]); the diamond list wants the
# first letter capital (Shape=Round) and returns nothing for "round".
SHAPES = (
    "round", "oval", "pear", "cushion", "heart",
    "marquise", "radiant", "princess", "asscher", "emerald",
)  # fmt: skip


def reject(what: str, value: object, allowed: Iterable[str]) -> NotOffered:
    return NotOffered(f"'{value}' is not a valid {what}. Valid: {', '.join(allowed)}.")


def shape(value: str | None) -> str | None:
    """'Oval', 'oval ' -> 'oval'. None stays None."""
    text = (value or "").strip().lower()
    if not text:
        return None
    if text not in SHAPES:
        raise reject("shape", value, SHAPES)
    return text


def one_of(value: str | None, allowed: tuple[str, ...], what: str) -> str | None:
    """Match without regard to case; return the exact spelling the API wants."""
    text = (value or "").strip()
    if not text:
        return None
    by_lower = {a.lower(): a for a in allowed}
    exact = by_lower.get(text.lower().replace(" ", "-"))
    if exact is None:
        raise reject(what, value, allowed)
    return exact
