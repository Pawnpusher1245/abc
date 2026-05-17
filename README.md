# polybot

Mean-reversion scalper for Polymarket binary markets.

## Structure

```
polybot/
├── main.py          # Entry point
├── config.py        # All tunable parameters
├── state.py         # Shared mutable state
├── registry.py      # Resolves slugs → token IDs
├── market_data.py   # WebSocket L2 streaming
├── inventory.py     # Position hydration & resyncs
├── execution.py     # Order building & submission
└── strategy.py      # Mean-reversion signal & trade logic
```

## Strategy

For each token the bot maintains a rolling window of mid-prices.  
It computes a z-score measuring how far the current mid has dropped below its recent mean.

| Condition | Action |
|---|---|
| z ≥ `ENTRY_Z_SCORE` | BUY — price has dropped sharply vs. its own history |
| z ≤ `EXIT_Z_SCORE` | SELL — price has recovered toward the mean (take profit) |
| z < −`STOP_LOSS_Z` | SELL — price kept falling (cut loss) |

## Setup

```bash
pip install websockets requests python-dotenv py-clob-client certifi
```

Create a `.env` file:
```
POLYMARKET_PRIVATE_KEY=0x...
MY_WALLET_ADDRESS=0x...
```

Update `TARGET_SLUGS` in `config.py` then:

```bash
python main.py
```

## Key parameters (`config.py`)

| Parameter | Default | Description |
|---|---|---|
| `ROLLING_WINDOW` | 60 | Mid-price samples to keep |
| `ENTRY_Z_SCORE` | 1.5 | Std devs below mean to enter |
| `EXIT_Z_SCORE` | 0.2 | Z-score at which to take profit |
| `STOP_LOSS_Z` | 3.0 | Max adverse z-score before cutting |
| `ORDER_SIZE` | 5.0 | Shares per entry |
| `MAX_EXPOSURE` | 10.0 | Max shares per token |
| `MAX_SPREAD` | 0.05 | Skip books wider than this |
