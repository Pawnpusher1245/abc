# strategy.py
# Mean-reversion strategy.
#
# Core idea:
#   - Maintain a rolling window of mid-prices for each token.
#   - Compute a z-score: how many std devs the current mid is below the mean.
#   - BUY when the mid has dropped sharply (z-score ≥ ENTRY_Z_SCORE).
#   - SELL when the mid recovers back toward the mean (z-score ≤ EXIT_Z_SCORE),
#     or cut the loss if it falls past STOP_LOSS_Z.

import asyncio
import statistics
import time
from collections import deque

import state
from config import (
    SCAN_INTERVAL_SEC,
    ROLLING_WINDOW,
    ENTRY_Z_SCORE,
    EXIT_Z_SCORE,
    STOP_LOSS_Z,
    MIN_SAMPLE_COUNT,
    MAX_SPREAD,
    MIN_MID_PRICE,
    MAX_MID_PRICE,
    MIN_ASK_SIZE,
    MAX_EXPOSURE,
    ORDER_SIZE,
    COOLDOWN_SEC,
)
from execution import safe_place_order


# ── Helpers ───────────────────────────────────────────────────────────────────

def _active(book_side: dict) -> dict:
    return {p: s for p, s in book_side.items() if s > 0.01}


def _mid(bids: dict, asks: dict) -> float | None:
    if not bids or not asks:
        return None
    return (max(bids) + min(asks)) / 2.0


def _z_score(history: deque, current_mid: float) -> float | None:
    """Returns how many std devs current_mid is BELOW the rolling mean (positive = below)."""
    if len(history) < MIN_SAMPLE_COUNT:
        return None
    mean = statistics.mean(history)
    try:
        std = statistics.stdev(history)
    except statistics.StatisticsError:
        return None
    if std < 1e-6:
        return None
    return (mean - current_mid) / std  # positive → price is below average


def _on_cooldown(token_id: str, now: float) -> bool:
    last = state.order_cooldown.get(token_id, 0.0)
    return (now - last) < COOLDOWN_SEC


# ── Main loop ─────────────────────────────────────────────────────────────────

async def strategy_loop(client) -> None:
    # Initialise price history deques
    for token_id in state.ALL_TOKEN_IDS:
        state.price_history[token_id] = deque(maxlen=ROLLING_WINDOW)

    while True:
        await asyncio.sleep(SCAN_INTERVAL_SEC)
        now = time.time()

        for token_id in state.ALL_TOKEN_IDS:
            book = state.live_books.get(token_id)
            if not book:
                continue

            bids = _active(book["bids"])
            asks = _active(book["asks"])

            if not bids or not asks:
                continue

            best_bid = max(bids)
            best_ask = min(asks)
            spread   = round(best_ask - best_bid, 4)
            mid      = _mid(bids, asks)

            if mid is None:
                continue

            # ── Book quality gate ─────────────────────────────────────────────
            if spread > MAX_SPREAD:
                continue
            if not (MIN_MID_PRICE < mid < MAX_MID_PRICE):
                continue

            # ── Update price history ──────────────────────────────────────────
            history = state.price_history[token_id]
            history.append(mid)

            z = _z_score(history, mid)
            if z is None:
                continue  # not enough history yet

            label            = state.TOKEN_LABEL.get(token_id, token_id[:8])
            current_exposure = state.local_inventory.get(token_id, 0.0)

            # ── PHASE 1: EXIT ─────────────────────────────────────────────────
            # Close the position when price has recovered OR stop-loss triggered.
            if current_exposure > 0:
                take_profit = z <= EXIT_Z_SCORE
                stop_loss   = z < -STOP_LOSS_Z   # z is negative when price is above mean

                if take_profit or stop_loss:
                    reason = "take-profit" if take_profit else "stop-loss"
                    if not _on_cooldown(token_id, now):
                        sell_price = best_bid  # cross the spread to guarantee a fill
                        print(
                            f"📤  EXIT [{reason}] {label} | "
                            f"z={z:+.2f} | mid={mid:.3f} | "
                            f"selling {current_exposure} @ ${sell_price}"
                        )
                        state.local_inventory[token_id] = 0.0
                        state.order_cooldown[token_id]  = now
                        asyncio.create_task(
                            safe_place_order(client, token_id, "SELL", sell_price, current_exposure)
                        )
                continue  # don't evaluate entry while we hold a position

            # ── PHASE 2: ENTRY ────────────────────────────────────────────────
            # Enter when the mid has dropped sharply below its recent average.
            if z >= ENTRY_Z_SCORE:
                # Make sure there's enough ask-side liquidity to fill us
                ask_size = asks.get(best_ask, 0.0)
                if ask_size < MIN_ASK_SIZE:
                    continue

                size_to_buy = min(ORDER_SIZE, MAX_EXPOSURE - current_exposure)
                if size_to_buy <= 0:
                    continue

                if not _on_cooldown(token_id, now):
                    print(
                        f"📥  ENTRY {label} | "
                        f"z={z:+.2f} | mid={mid:.3f} drops below mean | "
                        f"buying {size_to_buy} @ ${best_ask}"
                    )
                    state.local_inventory[token_id] = current_exposure + size_to_buy
                    state.order_cooldown[token_id]  = now
                    asyncio.create_task(
                        safe_place_order(client, token_id, "BUY", best_ask, size_to_buy)
                    )
