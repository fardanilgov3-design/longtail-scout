"""Regression tests for SECURITY-AUDIT-20261208 findings.

Stdlib only, no network. Run:  python3 tests/test_security_fixes.py
(or: python3 -m pytest tests/test_security_fixes.py)

Each test reproduces the audit's local fixture and asserts the fixed
behaviour. These are the exact fixtures from the audit report.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scout.config import is_valid_mint
from scout.memo import render_memo, write_memo
from scout.score import check_vetoes, score_token, _clamp, _f


def _base_data(**overrides):
    data = {
        "mint": "4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru",
        "name": "Test",
        "symbol": "TEST",
        "pool_address": "AYzvYWV6Q2pHWs18JRAesCZUzxRp6JVg8WavWbVmk1Gs",
        "dex": "pumpswap",
        "price_usd": 0.001,
        "liquidity_usd": 20000.0,
        "fdv_usd": 100000.0,
        "volume_h24_usd": 50000.0,
        "price_change_h24": 10.0,
        "price_change_h6": 5.0,
        "price_change_h1": 1.0,
        "buys_h24": 100,
        "sells_h24": 50,
        "unique_traders_h24": 120,
        "pool_created_at": "2026-12-08T00:00:00Z",
        "pool_age_hours": 5.0,
        "mint_authority": None,
        "freeze_authority": None,
        "locked_liquidity_pct": 100.0,
        "holder_count": None,
        "top10_share_pct": None,
        "comparables": [],
    }
    data.update(overrides)
    return data


def test_m01_traversal_rejected():
    """M-01: crafted mints must never write outside out/memos/."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    res = score_token(_base_data())
    for bad_mint in ("../../pwn1", "/tmp/audit-scout/abs-pwn", "a/b",
                     "../../README", ""):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                write_memo(tmp, _base_data(mint=bad_mint), res, now)
            except ValueError:
                continue  # expected: rejected
            raise AssertionError(f"M-01: mint {bad_mint!r} was NOT rejected")
    # A valid mint writes inside memos/ and only there.
    with tempfile.TemporaryDirectory() as tmp:
        path = write_memo(tmp, _base_data(), res, now)
        assert os.path.realpath(path).startswith(
            os.path.realpath(os.path.join(tmp, "memos")) + os.sep), path
        assert os.path.exists(path)


def test_m02_nan_inf_rejected():
    """M-02: NaN/inf from untrusted API data must not inflate scores
    or bypass vetoes (audit fixture: live mint + 'nan' liquidity)."""
    assert _f("nan") == 0.0
    assert _f("inf") == 0.0
    assert _f("-inf") == 0.0
    assert _f("123.45") == 123.45
    assert _clamp(float("nan")) == 0.0

    evil = _base_data(
        mint_authority="LiveMintAuthority1111111111111111111111",
        freeze_authority=None,
        liquidity_usd="nan",
        price_change_h24="nan",
        buys_h24="inf",
        pool_age_hours=5.0,
    )
    assert check_vetoes(evil), "M-02: veto did not fire on live mint + unknown liquidity"
    res = score_token(evil)
    assert res.rejected, f"M-02: token not REJECTED (verdict {res.verdict}, score {res.total})"
    # Same token with honest zeros: also REJECTED, similar low score.
    honest = _base_data(
        mint_authority="LiveMintAuthority1111111111111111111111",
        freeze_authority=None,
        liquidity_usd=0,
        price_change_h24=0,
        buys_h24=0,
        sells_h24=0,
        pool_age_hours=5.0,
    )
    res_honest = score_token(honest)
    assert res_honest.rejected
    assert abs(res.total - res_honest.total) < 5.0, (
        f"M-02: NaN score {res.total} diverges from honest score {res_honest.total}")


def test_l01_mint_validation():
    """L-01: mint/wallet validation accepts real base58, rejects junk."""
    assert is_valid_mint("4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru")
    assert is_valid_mint("6SjiDj8z9BrMdUCiYAYbJ4pqGM2ofpgWpKd8fuTG1qu8")
    for bad in ("a/b", "x?y,z", "short", "0OIl" + "A" * 40,
                "A" * 31, "A" * 45, "", None, 123):
        assert not is_valid_mint(bad), f"L-01: {bad!r} accepted as mint"


def test_l02_markdown_escaped():
    """L-02: evil token name/symbol must not inject links or break tables."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    evil = _base_data(
        name="Evil\n| injected | row |",
        symbol="A](https://evil.example/x",
    )
    res = score_token(evil)
    md = render_memo(evil, res, now)
    assert "](https://evil.example/x" not in md, "L-02: injected link survived"
    assert "| injected | row |" not in md, "L-02: injected table row survived"
    assert "A\\]\\(https://evil.example/x" in md, "L-02: symbol not escaped"


def test_l03_bad_json_type_degrades():
    """L-03: a JSON value of the wrong type must degrade to None,
    not crash a caller .get(). Tested via stubbed session."""
    from scout.geckoterminal import GeckoTerminalClient
    from scout.config import Config

    class FakeResp:
        def __init__(self, payload, status=200):
            self._payload = payload
            self.status_code = status
        def json(self):
            return self._payload

    class FakeSession:
        def __init__(self, payload):
            self.payload = payload
            self.headers = {}
        def get(self, *a, **k):
            return FakeResp(self.payload)

    cfg = Config()
    client = GeckoTerminalClient(cfg)
    client.session = FakeSession(["x"])  # list where a dict is expected
    assert client.token("4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru") is None
    client.session = FakeSession({"data": [{"attributes": {}}]})
    assert client.token("4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru") is not None


def test_l03_wallet_balances_garbage():
    """L-03: garbage RPC entries are skipped, valid ones kept."""
    from scout.solana import SolanaRpc

    class StubRpc(SolanaRpc):
        def _call(self, method, params):
            return {"value": [
                {"account": {"data": {"parsed": {"info": {
                    "mint": "4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru",
                    "tokenAmount": {"uiAmount": 5.0, "decimals": 6}}}}}},
                {"account": {"data": {"parsed": {"info": {
                    "mint": None,
                    "tokenAmount": {"uiAmount": 9.0}}}}}},
                {"account": {"data": {"parsed": {"info": {
                    "mint": "BadMint",
                    "tokenAmount": {"uiAmount": "not-a-number"}}}}}},
                None,
                {"account": None},
            ]}

    rpc = StubRpc("https://example.invalid")
    out = rpc.wallet_token_balances("4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru")
    assert out == [{"mint": "4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru",
                    "ui_amount": 5.0, "decimals": 6}], out


TESTS = [
    test_m01_traversal_rejected,
    test_m02_nan_inf_rejected,
    test_l01_mint_validation,
    test_l02_markdown_escaped,
    test_l03_bad_json_type_degrades,
    test_l03_wallet_balances_garbage,
]


if __name__ == "__main__":
    failed = 0
    for fn in TESTS:
        try:
            fn()
        except Exception as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc!r}")
        else:
            print(f"PASS {fn.__name__}")
    print(f"{len(TESTS) - failed}/{len(TESTS)} passed")
    sys.exit(1 if failed else 0)
