"""CoinGecko API client (public tier works keyless; Analyst key optional).

Every method returns parsed JSON or None on failure — the agent degrades
gracefully instead of crashing when an endpoint needs a higher plan.
Rate limits are respected internally; 429 responses back off and retry once.
"""
import time
from urllib.parse import quote

import requests

from .config import Config


class CoinGeckoClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        if cfg.has_key:
            # Demo/Analyst header for api.coingecko.com
            self.session.headers.update({"x-cg-demo-api-key": cfg.coingecko_api_key})
        self._last_call = 0.0

    def _get(self, path, params=None, expect="dict"):
        now = time.monotonic()
        wait = self.cfg.delay_s - (now - self._last_call)
        if wait > 0:
            time.sleep(wait)
        url = f"{self.cfg.coingecko_base_url}{path}"
        try:
            resp = self.session.get(url, params=params or {}, timeout=self.cfg.request_timeout_s)
        except requests.RequestException as exc:
            print(f"[coingecko] network error {path}: {exc} — retrying once in 10s")
            time.sleep(10)
            try:
                resp = self.session.get(url, params=params or {}, timeout=self.cfg.request_timeout_s)
            except requests.RequestException as exc2:
                print(f"[coingecko] network error on retry {path}: {exc2}")
                return None
        self._last_call = time.monotonic()
        if resp.status_code == 429:
            print(f"[coingecko] 429 on {path}; backing off 30s and retrying once")
            time.sleep(30)
            try:
                resp = self.session.get(url, params=params or {}, timeout=self.cfg.request_timeout_s)
            except requests.RequestException as exc:
                print(f"[coingecko] network error on retry {path}: {exc}")
                return None
        if resp.status_code in (401, 403):
            print(f"[coingecko] {resp.status_code} on {path} — endpoint needs a higher plan; skipping")
            return None
        if resp.status_code != 200:
            print(f"[coingecko] HTTP {resp.status_code} on {path}")
            return None
        try:
            data = resp.json()
        except ValueError:
            print(f"[coingecko] non-JSON response on {path}")
            return None
        # L-03: a JSON value of the wrong type must degrade to None,
        # not crash a caller that expects a dict (or a list).
        if expect == "dict" and not isinstance(data, dict):
            print(f"[coingecko] unexpected JSON type on {path}: {type(data).__name__}")
            return None
        if expect == "list" and not isinstance(data, list):
            print(f"[coingecko] unexpected JSON type on {path}: {type(data).__name__}")
            return None
        return data

    # -- scan inputs ------------------------------------------------------
    def trending_pools_solana(self):
        """Trending pools on Solana (GeckoTerminal onchain)."""
        return self._get("/onchain/networks/solana/trending_pools")

    def new_pools_solana(self):
        """New pools on Solana. May need Analyst plan; None means unavailable."""
        return self._get("/onchain/networks/solana/new_pools")

    def trending_search(self):
        return self._get("/search/trending")

    # -- enrichment -------------------------------------------------------
    def token(self, address):
        """Token detail: price, FDV, market cap, liquidity, volume."""
        return self._get(f"/onchain/networks/solana/tokens/{quote(address, safe='')}")

    def token_info(self, address):
        return self._get(f"/onchain/networks/solana/tokens/{quote(address, safe='')}/info")

    def pool(self, address):
        return self._get(f"/onchain/networks/solana/pools/{quote(address, safe='')}")

    def top_holders(self, address):
        """Top holders — Analyst plan. Returns None on public tier."""
        return self._get(f"/onchain/networks/solana/tokens/{quote(address, safe='')}/top_holders")

    def markets(self, category=None, per_page=50):
        params = {"vs_currency": "usd", "order": "market_cap_desc",
                  "per_page": per_page, "page": 1}
        if category:
            params["category"] = category
        return self._get("/coins/markets", params=params, expect="list")

    def ping(self):
        return self._get("/ping")
