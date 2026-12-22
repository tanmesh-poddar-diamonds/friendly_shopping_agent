"""Console shell: chat with the agent in a terminal. `python -m friendly_agent.run_console`

Reads ANTHROPIC_API_KEY from the environment or a .env file in the project root.
A fixed development principal is bound at session start (TODO: real identity later).
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from shopping_agent.types import ShoppingSessionContext, ShoppingSessionState
from shopping_agent_runtime import ShoppingAgent

from .backend import FriendlyBackend
from .config import build_config
from .transcripts import ConversationLog

SKILLS_DIR = Path(__file__).parent / "skills"


def build_agent() -> ShoppingAgent:
    return ShoppingAgent(
        backend=FriendlyBackend(), skills_dir=SKILLS_DIR, config=build_config()
    )


async def chat() -> None:
    load_dotenv(Path(__file__).parent.parent / ".env")
    agent = build_agent()
    conversations = ConversationLog.from_env()
    session = ShoppingSessionContext(
        session_id=f"console-{time.time_ns()}", user_id="dev-user"
    )
    state = ShoppingSessionState()
    messages: list[dict] = []
    print("Friendly Diamonds Advisor (console). Empty line or Ctrl+C to quit.\n")
    while True:
        try:
            text = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            break
        messages.append({"role": "user", "content": text})
        seen, started = [], time.monotonic()
        async for event in agent.stream_turn(messages, session, state):
            seen.append(event)
            kind, data = event.type, event.data
            if kind == "text_delta":
                print(data["text"], end="", flush=True)
            elif kind == "tool_call" and data.get("label"):
                print(f"\n  [{data['label']}]", flush=True)
            elif kind == "ui":
                print(f"\n  <{data['component']}> {json.dumps(data['payload'])[:600]}")
            elif kind == "error":
                print(f"\n  ! {data['message']}")
        print("\n")
        conversations.record_turn(session.session_id, text, seen, time.monotonic() - started, "console")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles are cp1252
    asyncio.run(chat())
