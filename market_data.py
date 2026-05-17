# market_data.py
# Maintains a real-time L2 order book in RAM via Polymarket's WebSocket feed.

import asyncio
import json
import ssl
import time

import certifi
import websockets

import state
from config import (
    WS_URI, WS_PING_INTERVAL, WS_PING_TIMEOUT,
    WS_ZOMBIE_TIMEOUT_SEC, RESYNC_INTERVAL_SEC,
)


async def stream_books() -> None:
    """Connects to the Polymarket WS feed and keeps live_books up to date."""

    # Initialise empty books for every token we care about
    for token in state.ALL_TOKEN_IDS:
        state.live_books[token] = {"bids": {}, "asks": {}}

    ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    backoff = 1.0

    while True:
        try:
            async with websockets.connect(
                WS_URI,
                ssl=ssl_ctx,
                ping_interval=WS_PING_INTERVAL,
                ping_timeout=WS_PING_TIMEOUT,
            ) as ws:
                subscribe_msg = {
                    "assets_ids": state.ALL_TOKEN_IDS,
                    "type": "market",
                    "custom_feature_enabled": True,
                }
                await ws.send(json.dumps(subscribe_msg))
                print(f"⚡  WS connected — streaming {len(state.ALL_TOKEN_IDS)} tokens")
                backoff = 1.0
                last_msg_time = time.time()

                while True:
                    # ── Control flags ────────────────────────────────────────
                    if state.force_resync:
                        print("🔄  Resync triggered — reconnecting WS...")
                        state.force_resync = False
                        break

                    if time.time() - last_msg_time > WS_ZOMBIE_TIMEOUT_SEC:
                        print("💀  WS zombie detected — forcing reconnect...")
                        break

                    # ── Receive ──────────────────────────────────────────────
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                        last_msg_time = time.time()
                    except asyncio.TimeoutError:
                        continue

                    # ── Parse ────────────────────────────────────────────────
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError:
                        continue

                    items = payload if isinstance(payload, list) else [payload]
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        _handle_message(item)

        except Exception as exc:
            print(f"⚠️  WS error: {exc}. Reconnecting in {backoff:.0f}s...")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)


def _handle_message(data: dict) -> None:
    event_type = data.get("event_type")

    if event_type == "book":
        # Full snapshot — wipe and rebuild
        asset_id = data.get("asset_id")
        if asset_id not in state.live_books:
            return
        state.live_books[asset_id] = {"bids": {}, "asks": {}}
        for b in data.get("bids", []):
            p = round(float(b["price"]), 4)
            state.live_books[asset_id]["bids"][p] = float(b["size"])
        for a in data.get("asks", []):
            p = round(float(a["price"]), 4)
            state.live_books[asset_id]["asks"][p] = float(a["size"])

    elif event_type == "price_change":
        # Incremental delta
        for pc in data.get("price_changes", []):
            asset_id = pc.get("asset_id")
            if asset_id not in state.live_books:
                continue
            price = round(float(pc["price"]), 4)
            size  = float(pc["size"])
            side  = pc.get("side")
            if side == "BUY":
                state.live_books[asset_id]["bids"][price] = size
            elif side == "SELL":
                state.live_books[asset_id]["asks"][price] = size


async def scheduled_resync() -> None:
    """Periodically forces a full WS reconnect to flush stale ghost orders."""
    while True:
        await asyncio.sleep(RESYNC_INTERVAL_SEC)
        print("🧹  Scheduled resync — flushing ghost orders...")
        state.force_resync = True
