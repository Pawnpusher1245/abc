# registry.py
# Resolves market slugs → token IDs and builds the pair map.

import json
import requests
from config import GAMMA_API
import state


def load_markets(slugs: list[str]) -> None:
    """
    Fetches token IDs for each slug and populates:
      state.ALL_TOKEN_IDS, state.PAIR_MAP, state.TOKEN_LABEL
    """
    for slug in slugs:
        url = f"{GAMMA_API}/events/keyset?slug={slug}"
        try:
            response = requests.get(url, timeout=10)
            events_data = response.json()
        except Exception as e:
            print(f"⚠️  Could not fetch slug '{slug}': {e}")
            continue

        if not events_data:
            print(f"⚠️  No event found for slug: {slug}")
            continue

        event = events_data[0]
        for market in event.get("markets", []):
            clob_token_string = market.get("clobTokenIds")
            if not clob_token_string:
                continue
            try:
                token_ids = json.loads(clob_token_string)
            except json.JSONDecodeError:
                continue

            if len(token_ids) != 2:
                continue  # binary markets only

            yes_token = str(token_ids[0])
            no_token  = str(token_ids[1])
            name      = market.get("question", slug)

            state.ALL_TOKEN_IDS.extend([yes_token, no_token])
            state.PAIR_MAP[yes_token] = no_token
            state.PAIR_MAP[no_token]  = yes_token
            state.TOKEN_LABEL[yes_token] = f"{name} [YES]"
            state.TOKEN_LABEL[no_token]  = f"{name} [NO]"

    print(f"✅  Registry loaded: {len(state.ALL_TOKEN_IDS)} tokens across "
          f"{len(state.ALL_TOKEN_IDS) // 2} markets.")
