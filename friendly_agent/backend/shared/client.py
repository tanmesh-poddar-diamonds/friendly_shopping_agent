"""HTTP layer: one GET helper with retries, a concurrency cap, and envelope unwrapping."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from .env import auth_headers, resolve_base_url


class FriendlyClient:
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.base_url = resolve_base_url()
        self._slots = asyncio.Semaphore(4)  # the backend drops connections under a burst
        self.http = client or httpx.AsyncClient(
            base_url=self.base_url,
            timeout=30,
            headers={
                "Accept": "application/json",
                "User-Agent": "friendly-agent/0.1",
                **auth_headers(),
            },
        )

    def _path(self, path: str) -> str:
        # The site's proxy maps /api/... onto PROXY; when PROXY already ends in /api the
        # prefix must not be doubled.
        if self.base_url.endswith("/api") and path.startswith("/api/"):
            return path[len("/api") :]
        return path

    async def get(self, path: str, **params: Any) -> Any:
        clean = {k: v for k, v in params.items() if v not in (None, "")}
        resp: httpx.Response | None = None
        for attempt in range(3):
            try:
                async with self._slots:
                    resp = await self.http.get(self._path(path), params=clean)
            except (httpx.TimeoutException, httpx.TransportError):
                if attempt == 2:
                    raise
            else:
                if resp.status_code not in (502, 503, 504) or attempt == 2:
                    break
            await asyncio.sleep(0.5 * (attempt + 1))
        assert resp is not None
        resp.raise_for_status()
        body = resp.json()
        if not body.get("success", True):
            raise RuntimeError(f"{path}: {body.get('message')}")
        return body["data"]
