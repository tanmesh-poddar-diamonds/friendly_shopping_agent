"""Replay the guest messages of recorded conversations against the agent.

    python -m friendly_agent.replay conversations/2026-12-21_184012_guest_ab12cd34.md
    python -m friendly_agent.replay conversations/            # every file in a folder

Each file runs in a fresh session; the turns print as they are recorded and are written
to a new ``replay`` conversation file, so two runs can be compared side by side. Replays
call the real model and the live catalog, so answers can differ from the original run.
"""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from shopping_agent.types import ShoppingSessionContext, ShoppingSessionState

from .run_console import build_agent
from .transcripts import DEFAULT_DIR, ConversationLog, guest_messages, render_turn


async def replay_file(agent, path: Path, log: ConversationLog) -> int:
    messages = guest_messages(path.read_text(encoding="utf-8"))
    print(f"\n=== {path.name}: {len(messages)} guest message(s) ===\n")
    session = ShoppingSessionContext(session_id=f"replay-{time.time_ns()}", user_id="dev-user")
    state, history = ShoppingSessionState(), []
    for number, text in enumerate(messages, 1):
        history.append({"role": "user", "content": text})
        seen, started = [], time.monotonic()
        async for event in agent.stream_turn(history, session, state):
            seen.append(event)
        elapsed = time.monotonic() - started
        log.record_turn(session.session_id, text, seen, elapsed, "replay")  # before printing
        print(render_turn(number, text, seen, elapsed))
    return len(messages)


async def main(targets: list[str]) -> int:
    load_dotenv(Path(__file__).parent.parent / ".env")
    files: list[Path] = []
    for target in targets or [str(DEFAULT_DIR)]:
        p = Path(target)
        files += sorted(p.glob("*.md")) if p.is_dir() else [p]
    files = [f for f in files if "_replay_" not in f.name]  # replays are outputs, not inputs
    if not files:
        print("No conversation files found.")
        return 1
    agent, log = build_agent(), ConversationLog.from_env()
    for path in files:
        await replay_file(agent, path, log)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles are cp1252
    sys.exit(asyncio.run(main(sys.argv[1:])))
