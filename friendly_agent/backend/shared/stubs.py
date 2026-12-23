"""Backend methods that are not wired yet (switched off in config.py).

Replace a stub with a real module (cart.py, orders.py, ...) when its API is wired.
"""

from __future__ import annotations

from shopping_agent.types import (
    Cart,
    FulfillmentOption,
    Order,
    Policy,
    ShoppingSessionContext,
    UserPreferences,
)


class NotWiredMixin:
    async def get_cart(self, session: ShoppingSessionContext) -> Cart:
        return Cart()

    async def add_to_cart(self, session: ShoppingSessionContext, product_id: str, quantity: int):
        raise NotImplementedError("TODO: wire the Laravel cart API")

    async def update_cart_item(
        self, session: ShoppingSessionContext, product_id: str, quantity: int
    ):
        raise NotImplementedError("TODO: wire the Laravel cart API")

    async def remove_from_cart(self, session: ShoppingSessionContext, product_id: str):
        raise NotImplementedError("TODO: wire the Laravel cart API")

    async def get_preferences(self, session: ShoppingSessionContext) -> UserPreferences:
        # TODO: bind a real principal once authentication exists.
        return UserPreferences(user_id=session.user_id)

    async def get_orders(self, session: ShoppingSessionContext, limit: int = 5) -> list[Order]:
        raise NotImplementedError("TODO: wire the Laravel orders API")

    async def get_order(self, session: ShoppingSessionContext, order_id: str) -> Order | None:
        raise NotImplementedError("TODO: wire the Laravel orders API")

    async def search_policies(self, session: ShoppingSessionContext, query: str) -> list[Policy]:
        raise NotImplementedError("TODO: serve returns, shipping, and certificate policy text")

    async def get_fulfillment_options(
        self, session: ShoppingSessionContext, product_ids: list[str]
    ) -> list[FulfillmentOption]:
        raise NotImplementedError("TODO: wire shipping estimates")
