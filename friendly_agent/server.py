"""The agent as a web service.

    uvicorn friendly_agent.server:create_app --factory --port 8000

Routes (the contract of the reference storefront UI in ui/, which is gitignored):
    GET  /health, /api/health    liveness
    POST /api/session            start a session; returns {"session_id", "name", "tier"}
    POST /api/chat               body {"message"}; header X-Session-Id; streams SSE events
    POST /api/reset              end the session and start a fresh one
    GET  /api/products[?limit]   ring settings, for the storefront's browse view
    GET  /api/products/{id}      one setting's details
    GET  /api/cart, /api/orders, /api/memory   empty until those systems are wired
    POST /api/cart/add           503 until the cart API is wired

After session start a request carries the session id alone: no field names a user.
Sessions live in this process's memory, so run one worker until a shared SessionStore
replaces it.
"""

import logging
import os
import time
from collections.abc import AsyncIterator
from pathlib import Path

import anthropic
from commerce_common.streaming import AgentEvent, to_sse
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from shopping_agent.types import (
    SearchFilters,
    ShoppingSessionContext,
    ShoppingSessionState,
)
from shopping_agent_runtime import ShoppingAgent
from starlette.background import BackgroundTask

from .run_console import build_agent
from .sessions import SessionConflictError, SessionRecord, SessionStore, session_dependency
from .transcripts import ConversationLog

logger = logging.getLogger("friendly_agent")

# TODO: replace with the authenticated customer once login is wired.
DEV_USER_ID = "dev-user"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class StartRequest(BaseModel):
    # The UI sends a profile id; identity is the server's to bind, so it is not read.
    user_id: str | None = None


class CartAddRequest(BaseModel):
    product_id: str
    quantity: int = 1


def create_app(agent: ShoppingAgent | None = None) -> FastAPI:
    load_dotenv(Path(__file__).parent.parent / ".env", override=False)
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO").upper())
    logging.getLogger("httpx").setLevel(logging.WARNING)

    agent = agent or build_agent()
    store: SessionStore[ShoppingSessionState] = SessionStore(ShoppingSessionState)
    conversations = ConversationLog.from_env()  # markdown files, gitignored
    current_session = session_dependency(store, "/api/session")

    app = FastAPI(title="Friendly Diamonds shopping agent", version="0.1.0")
    origins = [o.strip() for o in os.environ.get("FD_CORS_ORIGINS", "").split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def catalog_context() -> ShoppingSessionContext:
        return ShoppingSessionContext(session_id="catalog", user_id=DEV_USER_ID)

    @app.get("/health")
    @app.get("/api/health")
    async def health() -> dict[str, object]:
        return {
            "ok": True,
            "status": "ok",
            "skills": agent.skills.names,
            "model": agent.config.model,
        }

    @app.post("/api/session")
    async def start_session(body: StartRequest | None = None) -> dict[str, str | None]:
        record = store.start(DEV_USER_ID)
        return {
            "session_id": record.session_id,
            "user_id": record.user_id,
            "name": None,  # TODO: the signed-in customer's name
            "tier": None,
        }

    @app.post("/api/chat")
    async def chat(body: ChatRequest, record: current_session) -> StreamingResponse:
        record.messages.append({"role": "user", "content": body.message})
        context = ShoppingSessionContext(
            session_id=record.session_id,
            user_id=record.user_id,  # TODO: pass the customer's IANA timezone
        )
        return _stream(agent, store, record, context, conversations, body.message)

    @app.post("/api/reset")
    async def reset(record: current_session) -> dict[str, object]:
        store.reset(record)
        return {"ok": True, "session_id": store.start(DEV_USER_ID).session_id}

    # -- Browse: the catalog the storefront shows beside the chat -------------------

    @app.get("/api/products")
    async def list_products(limit: int = 24, style: str | None = None) -> dict[str, object]:
        attrs = {"kind": "setting", **({"style": style} if style else {})}
        products = await agent.backend.search_products(
            catalog_context(), "", SearchFilters(attributes=attrs), limit=max(1, min(limit, 100))
        )
        return {"products": [p.model_dump() for p in products]}

    @app.get("/api/products/{product_id:path}")
    async def get_product(product_id: str) -> dict[str, object]:
        details = await agent.backend.get_product_details(catalog_context(), product_id)
        if details is None:
            raise HTTPException(status_code=404, detail="Product not found")
        return details.model_dump()

    # -- Not wired yet: shaped as the UI expects, empty or refused ------------------

    @app.get("/api/cart")
    async def get_cart(record: current_session) -> dict[str, object]:
        return {"items": [], "item_count": 0, "subtotal": 0, "currency": "USD"}

    @app.post("/api/cart/add")
    async def add_to_cart(body: CartAddRequest, record: current_session) -> dict[str, object]:
        raise HTTPException(status_code=503, detail="The cart is not connected yet")

    @app.get("/api/orders")
    async def list_orders(record: current_session) -> dict[str, object]:
        return {"orders": []}

    @app.get("/api/memory")
    async def get_memory(record: current_session) -> dict[str, object]:
        return {"facts": []}

    return app


def _stream(
    agent: ShoppingAgent,
    store: SessionStore[ShoppingSessionState],
    record: SessionRecord[ShoppingSessionState],
    context: ShoppingSessionContext,
    conversations: ConversationLog,
    guest_text: str,
) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        seen: list[AgentEvent] = []
        started = time.monotonic()
        try:
            async for event in agent.stream_turn(record.messages, context, record.state):
                seen.append(event)
                if event.type == "turn_complete" and event.data.get("results_cleared"):
                    record.stored_messages = 0  # earlier messages changed: rewrite transcript
                yield to_sse(event)
        except anthropic.AuthenticationError:
            logger.warning("Anthropic rejected the API key")
            yield to_sse(AgentEvent.error("The assistant is not configured (API key rejected)."))
        except Exception as error:  # the client gets a safe event, the log gets the rest
            if "could not resolve authentication method" in str(error).lower():
                logger.warning("ANTHROPIC_API_KEY is not set")
                yield to_sse(AgentEvent.error("The assistant is not configured (no API key)."))
            else:
                logger.exception("chat turn failed")
                yield to_sse(AgentEvent.error("Something went wrong on our side. Please retry."))
        finally:  # also on a client disconnect: the turn so far is kept
            conversations.record_turn(
                record.session_id, guest_text, seen, time.monotonic() - started
            )

    def write_back() -> None:
        try:
            store.save(record)
        except SessionConflictError:
            stored = store.read_state(record.session_id)
            if stored is not None:
                record.version = stored[0]
                store.save(record)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        background=BackgroundTask(write_back),
    )
