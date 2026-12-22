"""Full conversations as markdown files, for testing and replaying edge cases.

One file per session under ``conversations/`` (gitignored): the guest's messages, the
advisor's replies, every tool call with its input, the cards shown, and the suggestion
chips. ``python -m friendly_agent.replay <file>`` runs a file's guest messages again.

Settings (environment):
    FD_LOG_CONVERSATIONS   "0" turns the log off (default on; turn it off for production)
    FD_CONVERSATIONS_DIR   where files go (default: ``conversations/`` in the project root)

The session id is a bearer token for the session, so files carry a short hash of it, never
the id itself. Logging never breaks a chat: any failure writing a file is logged and ignored.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from commerce_common.streaming import AgentEvent

logger = logging.getLogger("friendly_agent.transcripts")

DEFAULT_DIR = Path(__file__).parent.parent / "conversations"
_GUEST_MARK = "**Guest:**"


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.strip().splitlines() or [""])


def _clip(value: Any, limit: int = 300) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _describe_card(component: str, payload: dict[str, Any]) -> str:
    title = payload.get("title")
    head = f"`{component}`" + (f" “{title}”" if title else "")
    if component == "suggestions":
        return f"{head}: " + " · ".join(payload.get("suggestions", []))
    items = payload.get("items")
    if isinstance(items, list) and items:
        rows = []
        for item in items:
            product = item.get("product", item) if isinstance(item, dict) else {}
            attrs = product.get("attributes", {}) or {}
            bits = [
                str(product.get("title", "?")),
                f"${product.get('price')}" if product.get("price") is not None else "",
                f"{attrs['carat']}ct" if attrs.get("carat") else "",
                " ".join(filter(None, [attrs.get("color"), attrs.get("clarity"), attrs.get("cut")])),
                f"id `{product.get('product_id')}`" if product.get("product_id") else "",
            ]
            rows.append("  - " + " | ".join(b for b in bits if b))
        return head + "\n" + "\n".join(rows)
    return f"{head} {_clip(payload)}"


def render_turn(number: int, guest_text: str, events: list[AgentEvent], elapsed_s: float) -> str:
    """One turn as a markdown section."""
    calls, cards, results = [], [], {}
    reply = ""
    notes = []
    for event in events:
        data = event.data
        if event.type == "text_delta":
            reply += data.get("text", "")
        elif event.type == "tool_call" and not str(data.get("tool", "")).startswith("present_"):
            calls.append(data)
        elif event.type == "tool_result":
            results[data.get("id")] = data
        elif event.type == "ui":
            cards.append(_describe_card(data.get("component", "?"), data.get("payload", {})))
        elif event.type == "error":
            notes.append(f"error: {data.get('message')}")
        elif event.type == "turn_complete":
            usage = data.get("usage") or {}
            notes.append(f"stop `{data.get('stop_reason')}`" + (f", usage {_clip(usage, 120)}" if usage else ""))

    out = [f"## Turn {number} · {datetime.now():%H:%M:%S}", "", _GUEST_MARK, _quote(guest_text), ""]
    if calls:
        out.append("**Tool calls**")
        for call in calls:
            result = results.get(call.get("id"), {})
            status = result.get("status", "?")
            summary = f" — {_clip(result.get('summary'), 160)}" if result.get("summary") else ""
            out.append(f"- `{call.get('tool')}` {_clip(call.get('input', {}), 400)} → **{status}**{summary}")
        out.append("")
    if cards:
        out += ["**Cards shown**", *(f"- {card}" for card in cards), ""]
    out += ["**Advisor:**", _quote(reply or "(no text)"), ""]
    out.append(f"_{elapsed_s:.1f}s" + ("; " + "; ".join(notes) if notes else "") + "_")
    out.append("")
    return "\n".join(out)


class ConversationLog:
    def __init__(self, directory: Path | None) -> None:
        self.directory = directory  # None: logging is off
        self._files: dict[str, tuple[Path, int]] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls) -> ConversationLog:
        if os.environ.get("FD_LOG_CONVERSATIONS", "1") == "0":
            return cls(None)
        return cls(Path(os.environ.get("FD_CONVERSATIONS_DIR") or DEFAULT_DIR))

    @staticmethod
    def short_id(session_id: str) -> str:
        return hashlib.sha256(session_id.encode()).hexdigest()[:8]

    def record_turn(
        self,
        session_id: str,
        guest_text: str,
        events: list[AgentEvent],
        elapsed_s: float,
        label: str = "guest",
    ) -> Path | None:
        if self.directory is None:
            return None
        try:
            with self._lock:
                path, count = self._files.get(session_id, (None, 0))
                started = path is None
                if path is None:
                    self.directory.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
                    path = self.directory / f"{stamp}_{label}_{self.short_id(session_id)}.md"
                count += 1
                section = render_turn(count, guest_text, events, elapsed_s)
                with path.open("a", encoding="utf-8") as handle:
                    if started:
                        handle.write(
                            f"# Conversation {datetime.now():%Y-%m-%d %H:%M} · {label} · "
                            f"session {self.short_id(session_id)}\n\n"
                            "Recorded for testing. Replay the guest messages with "
                            f"`python -m friendly_agent.replay {path.name}`.\n\n"
                        )
                    handle.write(section + "\n")
                self._files[session_id] = (path, count)
                return path
        except Exception:  # never break a chat over a log file
            logger.exception("could not write the conversation log")
            return None


def guest_messages(markdown: str) -> list[str]:
    """The guest's messages from a conversation file, in order."""
    lines = markdown.splitlines()
    messages: list[str] = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == _GUEST_MARK:
            i += 1
            block: list[str] = []
            while i < len(lines) and lines[i].startswith(">"):
                block.append(re.sub(r"^> ?", "", lines[i]))
                i += 1
            messages.append("\n".join(block).strip())
        else:
            i += 1
    return [m for m in messages if m]
