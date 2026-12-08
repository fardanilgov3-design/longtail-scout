"""Solana RPC client (public endpoint, no key, read-only).

Used to verify a token mint's mint authority and freeze authority directly
from the mint account — the agent trusts the chain, not a third-party flag.
"""
import time

import requests


class SolanaRpc:
    def __init__(self, url: str, timeout_s: float = 20.0):
        self.url = url
        self.timeout_s = timeout_s
        self._id = 0

    def _call(self, method, params):
        self._id += 1
        try:
            resp = requests.post(
                self.url,
                json={"jsonrpc": "2.0", "id": self._id, "method": method, "params": params},
                timeout=self.timeout_s,
            )
        except requests.RequestException as exc:
            # One polite retry (transient proxy drops happen); a persistent
            # failure is recorded by the caller as UNVERIFIED, never as safe.
            print(f"[solana-rpc] network error {method}: {exc} — retrying once in 5s")
            time.sleep(5)
            try:
                resp = requests.post(
                    self.url,
                    json={"jsonrpc": "2.0", "id": self._id, "method": method, "params": params},
                    timeout=self.timeout_s,
                )
            except requests.RequestException as exc2:
                print(f"[solana-rpc] network error on retry {method}: {exc2}")
                return None
        if resp.status_code != 200:
            print(f"[solana-rpc] HTTP {resp.status_code} on {method}")
            return None
        try:
            return resp.json().get("result")
        except ValueError:
            print(f"[solana-rpc] non-JSON response on {method}")
            return None

    def mint_authorities(self, mint_address: str):
        """Return {'mint_authority': str|None, 'freeze_authority': str|None,
        'supply': str|None} for a token mint, or None if unreadable.
        An invalid address (not 32-byte base58) returns None — the token is
        then scored as 'unverifiable', never as safe."""
        if not isinstance(mint_address, str) or len(mint_address) < 32 or len(mint_address) > 44:
            print(f"[solana-rpc] invalid mint address (len {len(mint_address) if isinstance(mint_address, str) else 'n/a'}): {mint_address}")
            return None
        result = self._call("getAccountInfo", [
            mint_address, {"encoding": "jsonParsed", "commitment": "confirmed"},
        ])
        if not result or not result.get("value"):
            return None
        data = result["value"].get("data", {})
        parsed = data.get("parsed", {}).get("info", {}) if isinstance(data, dict) else {}
        if not parsed:
            return None
        return {
            "mint_authority": parsed.get("mintAuthority"),
            "freeze_authority": parsed.get("freezeAuthority"),
            "supply": parsed.get("supply"),
            "decimals": parsed.get("decimals"),
        }

    def wallet_token_balances(self, wallet_address: str):
        """SPL token balances of a wallet (for the optional wallet watch)."""
        result = self._call("getTokenAccountsByOwner", [
            wallet_address,
            {"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"},
            {"encoding": "jsonParsed", "commitment": "confirmed"},
        ])
        if not result or not isinstance(result.get("value"), list):
            return None
        out = []
        for acct in result["value"]:
            # L-03: every level is untrusted RPC data — guard against
            # non-dict levels and non-numeric amounts instead of crashing.
            if not isinstance(acct, dict):
                continue
            account = acct.get("account") or {}
            data = account.get("data") or {}
            parsed = data.get("parsed") or {}
            info = parsed.get("info") or {}
            if not isinstance(info, dict):
                continue
            mint = info.get("mint")
            if not isinstance(mint, str) or not mint:
                continue
            bal = info.get("tokenAmount") or {}
            try:
                ui_amount = float(bal.get("uiAmount") or 0)
            except (TypeError, ValueError):
                continue
            if ui_amount > 0:
                out.append({
                    "mint": mint,
                    "ui_amount": ui_amount,
                    "decimals": bal.get("decimals"),
                })
        return out
