# Production checklist

The agent works as a prototype today. These items are deliberately left for later. Do them
before real customers can reach it. Each one names the file to change.

## Before public traffic

- [ ] **Track the tests in git.** `.gitignore` hides `tests/test_agent.py`, `test_filters.py`,
      `test_server.py` and `test_transcripts.py` as "local-only". Un-ignore them; keep ignoring
      `tests/manual_test_cases.xlsx` and `~$*`. Run the offline tests by default
      (`pytest -m "not network"`) and the `network` tests on a schedule.
- [ ] **Fail clearly when configuration is missing.** `ANTHROPIC_API_KEY` is only noticed on the
      first chat. A missing `FD_API_KEY` makes `backend/shared/env.py` send an empty `fd-api-key` header,
      so searches misbehave without saying why. Check both at startup in `server.py`.
- [ ] **Conversation logging.** `FD_LOG_CONVERSATIONS` defaults to on (`transcripts.py`), so every
      guest message is written to a markdown file on local disk. Default it to off in production,
      or decide how long to keep customer text and where.
- [ ] **Limit who can spend your money.** `/api/session`, `/api/chat` and `/api/products` have no
      login and no rate limit. Add per-IP limits, a cap on messages per session and on sessions,
      and set a spending limit in the Anthropic account. Set `FD_CORS_ORIGINS` to the real site.
- [ ] **Sessions are in memory.** `sessions.py` keeps them in this process, so a restart loses every
      chat, and expiry or cleanup was not confirmed. Run one instance with idle-session expiry first;
      move to a shared store before running more than one.

## Soon after

- [ ] **Log upstream calls in the backend** (`backend/shared/client.py`): path, status, time, retries.
      Never log keys or headers.
- [ ] **Tighten timeouts.** The worst case is about 90 seconds (30s timeout, 3 tries). Use a shorter
      timeout and a total time budget.
- [ ] **One download at a time for the settings cache** (`backend/cyo/settings.py`). Two requests
      on an empty cache each crawl all 19 pages. Add a lock per cache key.

## Search quality

- [ ] A misspelled product name falls back to all settings (`named or items`). Return nothing or
      say the name was not found.
- [ ] The budget filter uses the selected metal's price only, so a ring that fits the budget in
      another metal can be dropped.
- [ ] Settings use per-shape flags; diamonds use `avail_shapes`. Check they agree.
- [ ] Diamond search fetches the setting on every call. Cache it briefly.
- [ ] `get_product_details` returns nothing for diamonds. Answer from search results or find the
      endpoint.
- [ ] The filter vocabulary lives in the `filters.py` of each backend folder, the notes in `config.py`, and `FILTERS.md`. Add a
      test that they agree. (`filters.py` names `test_filter_contract.py`; the real file is
      `tests/test_filters.py`.)
- [ ] Suggestion chips can reuse an old budget (for example "under $1,500" after asking for $2,000).

## Packaging and identity

- [ ] Start command and a Dockerfile; ignore `ui/`, `.venv/` and `conversations/`; read the port from
      the environment; use `/health` for the cloud health check.
- [ ] Real identity. Everyone is `dev-user` (`server.py`). Required before cart, orders or memory
      are switched on in `config.py`.
- [ ] Cart, orders, policies and fulfillment are stubs (`backend/stubs.py`). Wire each, then turn on
      its switch.

## Housekeeping

- [ ] Commit `vendor/`, the `backend/` folder and `requirements.txt`. The old `backend.py` still
      shows as deleted.
- [ ] Reinstall your own `.venv` (`pip install -r requirements.txt` from this folder) so it uses
      `vendor/` and not the old GitHub copy.
- [ ] To upgrade the engine, re-copy the three folders in `vendor/` and update `vendor/VENDORED.md`.
