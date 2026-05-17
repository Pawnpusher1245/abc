# config.py
# All tunable parameters in one place.

# ── Market slugs ──────────────────────────────────────────────────────────────
TARGET_SLUGS: list[str] = [
    "nvda-up-or-down-on-april-14-2026",
    "pltr-up-or-down-on-april-14-2026",
    "aapl-up-or-down-on-april-14-2026",
    "googl-up-or-down-on-april-14-2026",
    "tsla-up-or-down-on-april-14-2026",
    "coin-up-or-down-on-april-14-2026",
    "nflx-up-or-down-on-april-14-2026",
    "rklb-up-or-down-on-april-14-2026",
    "abnb-up-or-down-on-april-14-2026",
    "open-up-or-down-on-april-14-2026",
    "tsla-close-above-on-april-14-2026",
    "meta-close-above-on-april-14-2026",
    "googl-close-above-on-april-14-2026",
    "amzn-close-above-on-april-14-2026",
    "aapl-close-above-on-april-14-2026",
    "nvda-close-above-on-april-14-2026",
    "msft-close-above-on-april-14-2026",
]

# ── Mean-reversion parameters ─────────────────────────────────────────────────
ROLLING_WINDOW: int = 60           # Mid-price samples to keep per token
ENTRY_Z_SCORE: float = 1.5         # Std devs below mean required to trigger a buy
EXIT_Z_SCORE: float = 0.2          # Z-score recovery level to trigger a sell
STOP_LOSS_Z: float = 3.0           # Exit if z-score worsens past this (absolute)
MIN_SAMPLE_COUNT: int = 20         # Don't trade until we have enough history

# ── Book quality filters ──────────────────────────────────────────────────────
MAX_SPREAD: float = 0.05           # Skip books wider than this
MIN_MID_PRICE: float = 0.03        # Skip tokens priced near zero
MAX_MID_PRICE: float = 0.97        # Skip tokens priced near certainty
MIN_ASK_SIZE: float = 0.5          # Minimum ask-side liquidity to enter

# ── Position / risk ───────────────────────────────────────────────────────────
MAX_EXPOSURE: float = 10.0         # Maximum shares held per token
ORDER_SIZE: float = 5.0            # Shares per entry order
COOLDOWN_SEC: float = 10.0         # Minimum seconds between orders on same token

# ── Loop cadence ──────────────────────────────────────────────────────────────
SCAN_INTERVAL_SEC: float = 0.5     # Main loop cadence

# ── WebSocket ─────────────────────────────────────────────────────────────────
WS_URI: str = "wss://ws-subscriptions-clob.polymarket.com/ws/market"
WS_ZOMBIE_TIMEOUT_SEC: float = 15.0
WS_PING_INTERVAL: int = 20
WS_PING_TIMEOUT: int = 30
RESYNC_INTERVAL_SEC: int = 300

# ── API endpoints ─────────────────────────────────────────────────────────────
CLOB_HOST: str = "https://clob.polymarket.com"
GAMMA_API: str = "https://gamma-api.polymarket.com"
DATA_API: str = "https://data-api.polymarket.com"
