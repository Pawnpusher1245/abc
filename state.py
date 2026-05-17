# state.py
# Single source of truth for shared mutable state.
# Import and mutate these objects directly; never rebind the names.

import asyncio
from collections import deque
from typing import Dict, Deque

# ── Token registry ────────────────────────────────────────────────────────────
ALL_TOKEN_IDS: list[str] = []
PAIR_MAP: Dict[str, str] = {}       # yes_token ↔ no_token (bidirectional)
TOKEN_LABEL: Dict[str, str] = {}    # token_id → human-readable name

# ── Live order books ──────────────────────────────────────────────────────────
# Structure: { token_id: {"bids": {price: size}, "asks": {price: size}} }
live_books: Dict[str, dict] = {}

# ── Price history for mean-reversion signal ───────────────────────────────────
# Stores recent mid-prices per token (capped at ROLLING_WINDOW)
price_history: Dict[str, Deque[float]] = {}

# ── Position tracking ─────────────────────────────────────────────────────────
local_inventory: Dict[str, float] = {}   # optimistic; corrected by API resyncs
order_cooldown: Dict[str, float] = {}    # token_id → last order unix timestamp

# ── Control flags ─────────────────────────────────────────────────────────────
force_resync: bool = False

# ── Async primitives ──────────────────────────────────────────────────────────
clob_lock = asyncio.Lock()
