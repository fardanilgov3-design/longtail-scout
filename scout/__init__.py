"""Longtail Scout — autonomous due-diligence agent for Solana's long tail.

Pipeline: SCAN (trending + new Solana pools) -> ENRICH (token/pool data +
Solana RPC authority checks) -> SCORE (transparent 0-100 + red-flag vetoes)
-> MEMO (per-token memo, every figure linked to its source) -> WATCHLIST.
"""
__version__ = "0.1.0"
