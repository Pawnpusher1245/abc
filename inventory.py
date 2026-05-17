# inventory.py
# Fetches and resyncs wallet positions from the Polymarket data API.

import asyncio
import os
import time

import requests

import state
from config import DATA_API


def hydrate(user_address: str) -> None:
    """Loads all non-zero positions into local_inventory at startup."""
    url = f"{DATA_API}/positions?user={user_address}"
    print("Fetching wallet positions...")
    try:
        resp = requests.get(url, headers={"Accept": "application/json"}, timeout=10)
        resp.raise_for_status()
        for pos in resp.json():
            asset = str(pos.get("asset", ""))
            size  = float(pos.get("size", 0))
            if size > 0:
                state.local_inventory[asset] = size
        print("✅  Inventory loaded.")
    except Exception as exc:
        print(f"⚠️  Could not hydrate inventory: {exc}")


def resync_token(token_id: str) -> None:
    """
    Re-fetches a single token's position from the API to correct
    optimistic state after a partial fill or rejected order.
    """
    user_address = os.getenv("MY_WALLET_ADDRESS")
    if not user_address:
        return

    url = f"{DATA_API}/positions?user={user_address}"
    try:
        time.sleep(2.0)  # give indexer time to register the fill
        resp = requests.get(url, headers={"Accept": "application/json"}, timeout=10)
        resp.raise_for_status()
        positions = resp.json()

        new_size = 0.0
        for pos in positions:
            if str(pos.get("asset", "")) == token_id:
                new_size = float(pos.get("size", 0))
                break

        # Guard against indexer lag returning a false zero
        current = state.local_inventory.get(token_id, 0.0)
        if new_size == 0.0 and current > 0:
            print(f"⚠️  API returned 0 for {token_id[:8]}… but local is {current:.2f}. "
                  "Suspected indexer lag — ignoring.")
            return

        state.local_inventory[token_id] = new_size
        label = state.TOKEN_LABEL.get(token_id, token_id[:8])
        print(f"🔄  Resynced {label}: {new_size:.2f} shares")

    except Exception as exc:
        print(f"⚠️  Resync failed for {token_id[:8]}…: {exc}")


async def delayed_resync(token_id: str, delay_sec: float = 60.0) -> None:
    """Waits, then resyncs a token — used after sells to let the indexer settle."""
    await asyncio.sleep(delay_sec)
    label = state.TOKEN_LABEL.get(token_id, token_id[:8])
    print(f"🔄  Post-trade resync for {label}...")
    await asyncio.to_thread(resync_token, token_id)
