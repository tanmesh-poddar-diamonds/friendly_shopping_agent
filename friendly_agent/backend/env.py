"""Environment loading and connection settings for the Friendly Diamonds catalog API."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# friendly-agent/.env: this file is friendly_agent/backend/env.py, so the project root is
# three levels up.
load_dotenv(Path(__file__).parent.parent.parent / ".env", override=False)

MAX_PAGES = 30  # the whole ring list is 19 pages of 12
SETTINGS_CACHE_SECONDS = 300


def resolve_base_url() -> str:
    """The catalog API host: ``FD_BASE_URL``, else the site's own ``PROXY`` value, else the
    public site. A bare host gets ``https://``."""
    raw = os.environ.get("FD_BASE_URL") or os.environ.get("PROXY") or "https://friendlydiamonds.com"
    raw = raw.strip().rstrip("/")
    raw = raw.removesuffix("/**").removesuffix("/*").rstrip("/")  # a Nitro route wildcard
    return raw if "://" in raw else f"https://{raw}"


def auth_headers() -> dict[str, str]:
    """The headers the site's own proxy adds (nuxt proxy config): ``fd-api-key`` always,
    ``fd-api-office-key`` when set. Values come from the environment, never from code."""
    headers = {"fd-api-key": os.environ.get("FD_API_KEY", "")}
    office = os.environ.get("FD_API_OFFICE_KEY")
    if office and office != "false":
        headers["fd-api-office-key"] = office
    return headers
