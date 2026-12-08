"""Configuration for Longtail Scout. Keys come from the environment only;
the agent runs fine without a CoinGecko key (public tier, slower limits).
"""
import os
from dataclasses import dataclass


_BASE58_ALPHABET = frozenset("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")


def is_valid_mint(value):
    """A Solana mint/wallet address is a 32-44 char base58 string.

    Used before a value reaches an API URL, an RPC call, or a filename
    (audit M-01/L-01): anything else is rejected, never trusted.
    """
    return (
        isinstance(value, str)
        and 32 <= len(value) <= 44
        and all(ch in _BASE58_ALPHABET for ch in value)
    )


@dataclass(frozen=True)
class Config:
    coingecko_api_key: str = ""
    coingecko_base_url: str = "https://api.coingecko.com/api/v3"
    geckoterminal_base_url: str = "https://api.geckoterminal.com/api/v2"
    solana_rpc_url: str = "https://api.mainnet-beta.solana.com"
    watch_wallet: str = ""
    output_dir: str = "out"
    # Public tier is slow: be polite. Analyst key raises the ceiling.
    request_timeout_s: float = 20.0
    min_delay_between_calls_s: float = 1.2  # public tier (CoinGecko)
    min_delay_with_key_s: float = 0.15      # Analyst plan (500 RPM)
    # GeckoTerminal public tier: documented 30 calls/min; a 429 was
    # observed after ~10 fast calls on 8 Dec, so stay well under it.
    gt_delay_s: float = 3.0
    gt_delay_with_key_s: float = 0.15

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            coingecko_api_key=os.environ.get("COINGECKO_API_KEY", "").strip(),
            coingecko_base_url=os.environ.get(
                "COINGECKO_BASE_URL", "https://api.coingecko.com/api/v3"
            ).rstrip("/"),
            geckoterminal_base_url=os.environ.get(
                "GECKOTERMINAL_BASE_URL", "https://api.geckoterminal.com/api/v2"
            ).rstrip("/"),
            solana_rpc_url=os.environ.get(
                "SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com"
            ).rstrip("/"),
            watch_wallet=os.environ.get("WATCH_WALLET", "").strip(),
            output_dir=os.environ.get("OUTPUT_DIR", "out"),
        )

    @property
    def has_key(self) -> bool:
        return bool(self.coingecko_api_key)

    @property
    def delay_s(self) -> float:
        return self.min_delay_with_key_s if self.has_key else self.min_delay_between_calls_s

    @property
    def gt_delay(self) -> float:
        """Delay between GeckoTerminal calls (its own, stricter budget)."""
        return self.gt_delay_with_key_s if self.has_key else self.gt_delay_s
