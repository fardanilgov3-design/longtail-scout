"""GeckoTerminal API client (https://api.geckoterminal.com/api/v2).

This is the keyless on-chain path. CoinGecko's own /onchain/* endpoints
return 401 without a key (verified 8 Dec 2026) except the per-network
trending/new pools lists; GeckoTerminal serves the same data keyless —
tokens, pools, OHLCV, trades — with a documented 30 calls/min limit.
A 429 was observed after ~10 fast calls, so this client throttles itself
to one call per Config.gt_delay (3s on the public tier) and backs off
60s + one retry on 429.

Every method returns parsed JSON or None on failure; the agent degrades
gracefully instead of crashing when an endpoint is unavailable.
"""
import time
from urllib.parse import quote

import requests

from .config import Config


class GeckoTerminalClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        self._last_call = 0.0
        self.rate_limited = False  # set True if a 429 was hit this session

    def _get(self, path, params=None, expect="dict"):
        now = time.monotonic()
        wait = self.cfg.gt_delay - (now - self._last_call)
        if wait > 0:
            time.sleep(wait)
        url = f"{self.cfg.geckoterminal_base_url}{path}"
        try:
            resp = self.session.get(url, params=params or {}, timeout=self.cfg.request_timeout_s)
        except requests.RequestException as exc:
            # Transient proxy/connection drop: retry politely once after 10s,
            # then give up and let the caller degrade gracefully.
            print(f"[geckoterminal] network error {path}: {exc} — retrying once in 10s")
            time.sleep(10)
            try:
                resp = self.session.get(url, params=params or {}, timeout=self.cfg.request_timeout_s)
            except requests.RequestException as exc2:
                print(f"[geckoterminal] network error on retry {path}: {exc2}")
                return None
        self._last_call = time.monotonic()
        if resp.status_code == 429:
            self.rate_limited = True
            print(f"[geckoterminal] 429 on {path}; backing off 60s and retrying once")
            time.sleep(60)
            try:
                resp = self.session.get(url, params=params or {}, timeout=self.cfg.request_timeout_s)
            except requests.RequestException as exc:
                print(f"[geckoterminal] network error on retry {path}: {exc}")
                return None
            self._last_call = time.monotonic()
        if resp.status_code in (401, 403):
            print(f"[geckoterminal] {resp.status_code} on {path} — endpoint needs a key; skipping")
            return None
        if resp.status_code == 404:
            print(f"[geckoterminal] 404 on {path} — endpoint/resource does not exist")
            return None
        if resp.status_code != 200:
            print(f"[geckoterminal] HTTP {resp.status_code} on {path}")
            return None
        try:
            data = resp.json()
        except ValueError:
            print(f"[geckoterminal] non-JSON response on {path}")
            return None
        # L-03: a JSON value of the wrong type (e.g. a list where callers
        # expect a dict) must degrade to None, not crash a caller .get().
        if expect == "dict" and not isinstance(data, dict):
            print(f"[geckoterminal] unexpected JSON type on {path}: {type(data).__name__}")
            return None
        if expect == "list" and not isinstance(data, list):
            print(f"[geckoterminal] unexpected JSON type on {path}: {type(data).__name__}")
            return None
        return data

    # -- scan inputs ------------------------------------------------------
    def trending_pools_solana(self):
        """Trending pools on Solana (GeckoTerminal onchain)."""
        return self._get("/networks/solana/trending_pools")

    def new_pools_solana(self):
        """New pools on Solana, newest first."""
        return self._get("/networks/solana/new_pools")

    # -- enrichment -------------------------------------------------------
    def token(self, address):
        """Token detail: price, FDV, market cap, liquidity, volume."""
        return self._get(f"/networks/solana/tokens/{quote(address, safe='')}")

    def tokens_multi(self, addresses):
        """Batch token detail for up to 30 addresses (saves quota)."""
        # L-01: reject any address that could break the batch URL.
        clean = [a for a in addresses
                 if isinstance(a, str) and "," not in a and "/" not in a]
        if not clean:
            return None
        joined = ",".join(clean)
        return self._get(f"/networks/solana/tokens/multi/{quote(joined, safe=',')}")

    def token_info(self, address):
        """Token metadata: websites, socials, description, CoinGecko coin id."""
        return self._get(f"/networks/solana/tokens/{quote(address, safe='')}/info")

    def token_pools(self, address):
        """Pools for a token, most liquid first."""
        return self._get(f"/networks/solana/tokens/{quote(address, safe='')}/pools")

    def pool(self, address):
        """Pool detail incl. locked_liquidity_percentage and pool_created_at."""
        return self._get(f"/networks/solana/pools/{quote(address, safe='')}")

    def pool_ohlcv_hour(self, address, limit=24):
        """Hourly OHLCV for a pool (token-level OHLCV needs a key; pool works)."""
        return self._get(f"/networks/solana/pools/{quote(address, safe='')}/ohlcv/hour",
                         params={"aggregate": 1, "limit": limit})

    def pool_trades(self, address):
        """Recent trades for a pool (kind, volume, is_anomalous, tx hash)."""
        return self._get(f"/networks/solana/pools/{quote(address, safe='')}/trades")

    def search_pools(self, query):
        """Search pools by token name/symbol/address (keyless here)."""
        return self._get("/search/pools", params={"query": query, "network": "solana"})
