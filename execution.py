# execution.py
# Handles order creation, stale-price validation, and inventory rollback.

import asyncio

from py_clob_client.client import ClobClient
from py_clob_client.clob_types import OrderArgs
from py_clob_client.order_builder.constants import BUY, SELL

import state
from inventory import resync_token, delayed_resync


def _active(book_side: dict) -> dict:
    """Strip dust entries (size ≤ 0.01) from a book side."""
    return {p: s for p, s in book_side.items() if s > 0.01}


def _rollback(token_id: str, side: str, size: float) -> None:
    """Undo the optimistic inventory update made before an aborted order."""
    if side == "BUY":
        state.local_inventory[token_id] = max(
            0.0, state.local_inventory.get(token_id, 0.0) - size
        )
    else:
        state.local_inventory[token_id] = state.local_inventory.get(token_id, 0.0) + size


def place_order(
    client: ClobClient,
    token_id: str,
    side: str,     # "BUY" or "SELL"
    price: float,
    size: float,
) -> None:
    """
    Validates the order against the live book, then submits it.
    Rolls back the optimistic inventory state if the order is stale or fails.
    """
    book = state.live_books.get(token_id)
    if not book:
        _rollback(token_id, side, size)
        return

    bids = _active(book["bids"])
    asks = _active(book["asks"])

    if not bids or not asks:
        print(f"⚠️  Empty book for {token_id[:8]}… — aborting order.")
        _rollback(token_id, side, size)
        return

    live_best_ask = min(asks)
    live_best_bid = max(bids)

    # ── Stale price checks ────────────────────────────────────────────────────
    if side == "BUY" and price < live_best_ask:
        print(f"⚠️  Stale BUY: target ${price} < live ask ${live_best_ask}. Skipping.")
        _rollback(token_id, side, size)
        return

    if side == "SELL" and price > live_best_bid:
        print(f"⚠️  Stale SELL: target ${price} > live bid ${live_best_bid}. Skipping.")
        _rollback(token_id, side, size)
        return

    # ── Submit ────────────────────────────────────────────────────────────────
    label = state.TOKEN_LABEL.get(token_id, token_id[:8])
    print(f"🚀  {side} {size} shares of {label} @ ${price}")

    try:
        order_args = OrderArgs(
            price=price,
            size=size,
            side=BUY if side == "BUY" else SELL,
            token_id=token_id,
        )
        signed   = client.create_order(order_args)
        response = client.post_order(signed)

        if response and response.get("success"):
            print(f"✅  Filled — order ID: {response.get('orderID')}")
            client.cancel_all()
            if side == "SELL":
                asyncio.create_task(delayed_resync(token_id, delay_sec=60.0))
        else:
            print(f"❌  Rejected by CLOB: {response}")
            resync_token(token_id)

    except Exception as exc:
        print(f"💥  Order error: {exc}")
        resync_token(token_id)


async def safe_place_order(
    client: ClobClient,
    token_id: str,
    side: str,
    price: float,
    size: float,
) -> None:
    """Thread-safe wrapper: serialises all order submissions through clob_lock."""
    async with state.clob_lock:
        await asyncio.to_thread(place_order, client, token_id, side, price, size)
