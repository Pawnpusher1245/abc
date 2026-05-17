# main.py
# Entry point. Authenticates, hydrates inventory, and starts all async tasks.

import asyncio
import os
import sys
import traceback

from dotenv import load_dotenv
from py_clob_client.client import ClobClient

from config import CLOB_HOST, TARGET_SLUGS
from registry import load_markets
from inventory import hydrate
from market_data import stream_books, scheduled_resync
from strategy import strategy_loop


async def run(client: ClobClient, wallet_address: str) -> None:
    print("Authenticating...")
    creds = client.create_or_derive_api_creds()
    client.set_api_creds(creds)

    await asyncio.to_thread(hydrate, wallet_address)

    print("\n▶  Bot started.\n")

    try:
        await asyncio.gather(
            stream_books(),
            strategy_loop(client),
            scheduled_resync(),
        )
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        print(f"Fatal error: {exc}")
        traceback.print_exc()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    load_dotenv()
    api_key        = os.getenv("POLYMARKET_PRIVATE_KEY")
    wallet_address = os.getenv("MY_WALLET_ADDRESS")

    if not api_key or not wallet_address:
        print("❌  Set POLYMARKET_PRIVATE_KEY and MY_WALLET_ADDRESS in your .env file.")
        sys.exit(1)

    load_markets(TARGET_SLUGS)

    client = ClobClient(
        CLOB_HOST,
        key=api_key,
        chain_id=137,
        signature_type=1,
        funder=wallet_address,
    )

    try:
        asyncio.run(run(client, wallet_address))
    except KeyboardInterrupt:
        print("\n🛑  Stopped.")
    except Exception as exc:
        print(f"\n❌  Crash: {exc}")
        traceback.print_exc()
