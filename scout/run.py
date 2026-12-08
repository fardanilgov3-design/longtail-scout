"""Longtail Scout CLI.

    python3 -m scout.run --scan            # one scan -> out/watchlist.md + out/watchlist.json
    python3 -m scout.run --token <mint>    # due-diligence memo for one token
    python3 -m scout.run --watch 0x...     # wallet watch (optional)

Pipeline: SCAN (GeckoTerminal trending + new Solana pools) -> ENRICH
(token batch, pool detail, Solana RPC mint/freeze authority) -> SCORE
(transparent 0-100 + red-flag vetoes) -> MEMO + WATCHLIST.

Read-only network calls only: GeckoTerminal, CoinGecko, Solana RPC.
No API key needed; COINGECKO_API_KEY is read from the environment (or
.env) if present and only raises rate limits. No key is ever committed.
"""
import argparse
import json
import math
import os
import sys
import time
from datetime import datetime, timezone

from .config import Config, is_valid_mint
from .coingecko import CoinGeckoClient
from .geckoterminal import GeckoTerminalClient
from .memo import render_memo, write_memo
from .score import score_token
from .solana import SolanaRpc

MAX_CANDIDATES = 10
# Quote-side / blue-chip tokens that are never the long-tail candidate.
SKIP_SYMBOLS = {"SOL", "WSOL", "USDC", "USDT", "WBTC", "ETH", "WETH", "JUP", "RAY"}


def load_dotenv(path=".env"):
    """Minimal .env loader (no extra dependency). Never logs values."""
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ and value:
            os.environ[key] = value


def _f(value, default=0.0):
    """Best-effort float parse. Non-finite values (NaN/inf) are rejected
    and mapped to the default (see scout.score._f, M-02)."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def _esc_md(value):
    """Escape Markdown metacharacters in untrusted API strings so a token
    name/symbol cannot break tables or inject links (L-02)."""
    if value is None:
        return ""
    text = str(value).replace("\n", " ").replace("\r", " ")
    # Backslash FIRST: escaping it last would double-escape the
    # backslashes just added for the other characters.
    for ch in ("\\", "|", "[", "]", "(", ")", "`"):
        text = text.replace(ch, "\\" + ch)
    return text


def _int_or_zero(value):
    """int() with a guard: non-finite floats raise on int() (L-03)."""
    v = _f(value)
    return int(v) if math.isfinite(v) else 0


def _pool_age_hours(created_at):
    if not created_at:
        return None
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0)


def _base_mint(pool_obj):
    """Base-token mint from a GeckoTerminal pool object's relationships.
    Returns None for a missing or malformed mint (M-01: an unvalidated
    mint must never reach a filename or an API URL)."""
    try:
        rel = pool_obj["relationships"]["base_token"]["data"]["id"]
    except (KeyError, TypeError):
        return None
    mint = rel.split("solana_", 1)[-1] if rel.startswith("solana_") else rel
    return mint if is_valid_mint(mint) else None


def _dex(pool_obj):
    """DEX id from a GeckoTerminal pool object's relationships."""
    try:
        return pool_obj["relationships"]["dex"]["data"]["id"]
    except (KeyError, TypeError):
        return ""


def _pool_attrs(pool_obj):
    return pool_obj.get("attributes", {}) or {}


def collect_candidates(gt, issues):
    """Trending + new Solana pools -> deduped candidate list (base tokens).

    Takes up to 5 from each list so the scan mixes established momentum
    (trending) with fresh launches (new pools) instead of filling up on
    trending alone.
    """
    candidates = {}  # mint -> {pool_address, dex, pool attrs snapshot}
    per_source_cap = MAX_CANDIDATES // 2
    for label, fetcher in (("trending", gt.trending_pools_solana),
                           ("new", gt.new_pools_solana)):
        resp = fetcher()
        if not resp or not isinstance(resp.get("data"), list):
            issues.append(f"GeckoTerminal {label}_pools returned no data (endpoint down or rate-limited)")
            continue
        taken = 0
        for pool_obj in resp["data"]:
            if taken >= per_source_cap:
                break
            attrs = _pool_attrs(pool_obj)
            mint = _base_mint(pool_obj)
            if not mint or mint in candidates:
                continue
            name = attrs.get("name", "")
            symbol = name.split(" / ")[0].strip().upper() if " / " in name else ""
            if symbol in SKIP_SYMBOLS:
                continue
            candidates[mint] = {
                "mint": mint,
                "pool_address": attrs.get("address", ""),
                "dex": _dex(pool_obj),
                "name": name.split(" / ")[0].strip() if " / " in name else name,
                "symbol": symbol or "?",
                "source": label,
                "liquidity_usd": _f(attrs.get("reserve_in_usd")),
                "fdv_usd": _f(attrs.get("fdv_usd")),
                "volume_h24_usd": _f((attrs.get("volume_usd") or {}).get("h24")),
                "price_usd": _f(attrs.get("base_token_price_usd")),
                "price_change_h24": _f((attrs.get("price_change_percentage") or {}).get("h24")),
                "price_change_h6": _f((attrs.get("price_change_percentage") or {}).get("h6")),
                "price_change_h1": _f((attrs.get("price_change_percentage") or {}).get("h1")),
                "buys_h24": _f((attrs.get("transactions") or {}).get("h24", {}).get("buys")),
                "sells_h24": _f((attrs.get("transactions") or {}).get("h24", {}).get("sells")),
                "unique_traders_h24": _int_or_zero((attrs.get("transactions") or {}).get("h24", {}).get("buyers"))
                                          + _int_or_zero((attrs.get("transactions") or {}).get("h24", {}).get("sellers")),
                "pool_created_at": attrs.get("pool_created_at"),
                "pool_age_hours": _pool_age_hours(attrs.get("pool_created_at")),
            }
            taken += 1
        if len(candidates) >= MAX_CANDIDATES:
            break
    return list(candidates.values())


def enrich_candidates(gt, rpc, candidates, issues):
    """Batch token data + per-pool detail + RPC authority checks."""
    # 1) Batch token detail (one call for up to 30 mints).
    mints = [c["mint"] for c in candidates]
    token_by_mint = {}
    resp = gt.tokens_multi(mints) if mints else None
    if resp and isinstance(resp.get("data"), list):
        for tok in resp["data"]:
            if not isinstance(tok, dict):
                continue
            a = tok.get("attributes", {}) or {}
            token_by_mint[a.get("address", "")] = a
    else:
        issues.append("GeckoTerminal tokens/multi returned no data — token-level figures fall back to pool data")
    for c in candidates:
        t = token_by_mint.get(c["mint"], {})
        if t:
            c["name"] = t.get("name") or c["name"]
            c["symbol"] = t.get("symbol") or c["symbol"]
            c["price_usd"] = _f(t.get("price_usd"), c["price_usd"])
            c["fdv_usd"] = _f(t.get("fdv_usd"), c["fdv_usd"])
            c["market_cap_usd"] = _f(t.get("market_cap_usd"))
            c["volume_h24_usd"] = _f((t.get("volume_usd") or {}).get("h24"), c["volume_h24_usd"])
            c["liquidity_usd"] = _f(t.get("total_reserve_in_usd"), c["liquidity_usd"])
            c["coingecko_coin_id"] = t.get("coingecko_coin_id")
        c["holder_count"] = None      # no keyless holder source (see score.py)
        c["top10_share_pct"] = None
    # 2) Pool detail per candidate (locked liquidity + confirmed pool age).
    for c in candidates:
        if not c["pool_address"]:
            continue
        resp = gt.pool(c["pool_address"])
        if resp and isinstance(resp.get("data"), dict):
            a = resp["data"].get("attributes", {}) or {}
            locked = a.get("locked_liquidity_percentage")
            c["locked_liquidity_pct"] = _f(locked) if locked is not None else None
            if a.get("pool_created_at"):
                c["pool_created_at"] = a["pool_created_at"]
                c["pool_age_hours"] = _pool_age_hours(a["pool_created_at"])
        else:
            c["locked_liquidity_pct"] = None
            issues.append(f"Pool detail unavailable for {c['symbol']} ({c['pool_address'][:8]}…) — locked liquidity unknown")
    # 3) Mint/freeze authority via Solana RPC (one call per token).
    for c in candidates:
        auth = rpc.mint_authorities(c["mint"])
        if auth is None:
            c["mint_authority"] = "?"
            c["freeze_authority"] = "?"
            issues.append(f"Solana RPC could not read mint {c['symbol']} — authorities UNVERIFIED")
        else:
            c["mint_authority"] = auth.get("mint_authority")
            c["freeze_authority"] = auth.get("freeze_authority")
        time.sleep(0.3)  # be polite to the shared public RPC
    return candidates


def category_context(cg):
    """Solana-ecosystem comparables: median 24h change + top-5 by mcap."""
    markets = cg.markets(category="solana-ecosystem", per_page=50)
    if not isinstance(markets, list) or not markets:
        return None, [], "Category comparables unavailable (CoinGecko markets call failed)."
    changes = sorted(_f(m.get("price_change_percentage_24h")) for m in markets)
    median = changes[len(changes) // 2] if changes else None
    top = sorted(markets, key=lambda m: _f(m.get("market_cap")), reverse=True)[:5]
    note = (f"Category median 24h change (solana-ecosystem, {len(markets)} coins): "
            f"{median:+.1f}%. Comparables below are the top 5 by market cap.")
    return median, top, note


def _fmt_price(value):
    """Human price formatting (no scientific notation for tiny prices)."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "n/a"
    if v == 0:
        return "$0"
    if v >= 1:
        return f"${v:,.2f}"
    if v >= 0.01:
        return f"${v:.4f}"
    # Tiny prices: fixed-point, trimmed (never scientific notation).
    return "$" + f"{v:.10f}".rstrip("0").rstrip(".")


def write_watchlist(out_dir, scan_time, ranked, rejected, issues, gt_rate_limited):
    os.makedirs(out_dir, exist_ok=True)
    ts = scan_time.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    holder_note = ("Holder health: **unavailable — not scored** (no reliable keyless "
                   "holder source). Its 20 points were redistributed proportionally "
                   "across the other four sub-scores. Nothing was invented.")

    lines = [
        f"# Longtail Scout — watchlist {scan_time.strftime('%Y-%m-%d')}",
        "",
        f"Scan: {ts} · {len(ranked)} ranked · {len(rejected)} rejected · "
        f"Endpoints: GeckoTerminal (trending/new pools, tokens/multi, pool detail), "
        f"CoinGecko (coins/markets solana-ecosystem), Solana RPC (mint/freeze authority).",
        "",
        holder_note,
        "",
        "## Ranked watchlist",
        "",
        "| # | Token | Score | Verdict | Price | Liquidity | 24h | Memo |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, (data, res) in enumerate(ranked, 1):
        pool_url = f"https://www.geckoterminal.com/solana/pools/{data['pool_address']}"
        memo = f"out/memos/{data['mint']}.md"
        lines.append(f"| {i} | [{_esc_md(data['symbol'])}]({pool_url}) | {res.total:.1f} | {res.verdict} | "
                     f"{_fmt_price(data['price_usd'])} | ${data['liquidity_usd']:,.0f} | "
                     f"{data['price_change_h24']:+.1f}% | [memo]({memo}) |")
    lines.append("")
    if rejected:
        lines.append("## Rejected (red-flag veto — not ranked)")
        lines.append("")
        for data, res in rejected:
            lines.append(f"- **{data['symbol']}** ({data['name']}) — " + "; ".join(res.vetoes))
        lines.append("")
    if issues:
        lines.append("## Scan notes / issues")
        lines.append("")
        for issue in issues:
            lines.append(f"- {issue}")
        if gt_rate_limited:
            lines.append("- GeckoTerminal returned a 429 during this run; the client backed off 60s and retried once.")
        lines.append("")
    lines.append("*Data by CoinGecko. This is a heuristic screen, not investment advice.*")
    lines.append("")
    md_path = os.path.join(out_dir, "watchlist.md")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    payload = {
        "scan_time_utc": ts,
        "holder_data_available": False,
        "holder_note": "Holder health unavailable keyless; 20 points redistributed proportionally (each weight / 0.80).",
        "weights_used": ranked[0][1].weights_used if ranked else {},
        "ranked": [
            {"rank": i, "mint": d["mint"], "symbol": d["symbol"], "name": d["name"],
             "pool_address": d["pool_address"], "dex": d["dex"], "score": r.total,
             "verdict": r.verdict, "subscores": r.subscores,
             "price_usd": d["price_usd"], "liquidity_usd": d["liquidity_usd"],
             "fdv_usd": d["fdv_usd"], "volume_h24_usd": d["volume_h24_usd"],
             "price_change_h24": d["price_change_h24"],
             "mint_authority": d.get("mint_authority"), "freeze_authority": d.get("freeze_authority"),
             "locked_liquidity_pct": d.get("locked_liquidity_pct"),
             "pool_age_hours": d.get("pool_age_hours"), "warnings": r.warnings}
            for i, (d, r) in enumerate(ranked, 1)
        ],
        "rejected": [
            {"mint": d["mint"], "symbol": d["symbol"], "name": d["name"],
             "pool_address": d.get("pool_address", ""), "dex": d.get("dex", ""),
             "score": r.total, "verdict": r.verdict, "vetoes": r.vetoes, "warnings": r.warnings,
             "price_usd": d["price_usd"], "liquidity_usd": d["liquidity_usd"]}
            for d, r in rejected
        ],
        "issues": issues,
        "geckoterminal_rate_limited": gt_rate_limited,
    }
    json_path = os.path.join(out_dir, "watchlist.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    return md_path, json_path


def do_scan(cfg):
    scan_time = datetime.now(timezone.utc)
    gt = GeckoTerminalClient(cfg)
    cg = CoinGeckoClient(cfg)
    rpc = SolanaRpc(cfg.solana_rpc_url, cfg.request_timeout_s)
    issues = []

    print("[scan] fetching trending + new Solana pools (GeckoTerminal)…")
    candidates = collect_candidates(gt, issues)
    print(f"[scan] {len(candidates)} candidates")
    if not candidates:
        print("[scan] no candidates — scan aborted; see issues in output")
        return 1
    print("[scan] enriching: token batch, pool detail, Solana RPC authority checks…")
    candidates = enrich_candidates(gt, rpc, candidates, issues)
    median_h24, comparables, cat_note = category_context(cg)
    if median_h24 is not None:
        print(f"[scan] solana-ecosystem median 24h change: {median_h24:+.1f}%")

    ranked, rejected = [], []
    for c in candidates:
        c["comparables"] = comparables
        res = score_token(c, category_median_h24=median_h24)
        (rejected if res.rejected else ranked).append((c, res))
        write_memo(cfg.output_dir, c, res, scan_time, cat_note)
    ranked.sort(key=lambda pair: pair[1].total, reverse=True)

    md_path, json_path = write_watchlist(cfg.output_dir, scan_time, ranked, rejected,
                                         issues, gt.rate_limited)
    print(f"[scan] ranked {len(ranked)}, rejected {len(rejected)}")
    for i, (d, r) in enumerate(ranked, 1):
        print(f"  #{i} {d['symbol']:>10}  {r.total:5.1f}  {r.verdict}")
    for d, r in rejected:
        print(f"  ✗  {d['symbol']:>10}  REJECTED — {'; '.join(r.vetoes)}")
    print(f"[scan] wrote {md_path} and {json_path} (+ memos in {cfg.output_dir}/memos/)")
    return 0


def do_token(cfg, mint):
    if not is_valid_mint(mint):
        print(f"[token] invalid mint address (expected 32-44 char base58): {mint!r}")
        return 2
    scan_time = datetime.now(timezone.utc)
    gt = GeckoTerminalClient(cfg)
    cg = CoinGeckoClient(cfg)
    rpc = SolanaRpc(cfg.solana_rpc_url, cfg.request_timeout_s)

    print(f"[token] fetching {mint} (GeckoTerminal)…")
    tok = gt.token(mint)
    if not tok or not tok.get("data"):
        print(f"[token] token {mint} not found on GeckoTerminal")
        return 1
    a = tok["data"].get("attributes", {}) or {}
    pools = gt.token_pools(mint)
    pool_obj = None
    if pools and isinstance(pools.get("data"), list) and pools["data"]:
        pool_obj = pools["data"][0]
    pa = _pool_attrs(pool_obj) if pool_obj else {}
    data = {
        "mint": mint,
        "name": a.get("name", "?"),
        "symbol": a.get("symbol", "?"),
        "pool_address": pa.get("address", ""),
        "dex": _dex(pool_obj) if pool_obj else "",
        "price_usd": _f(a.get("price_usd")),
        "fdv_usd": _f(a.get("fdv_usd")),
        "market_cap_usd": _f(a.get("market_cap_usd")),
        "liquidity_usd": _f(a.get("total_reserve_in_usd"), _f(pa.get("reserve_in_usd"))),
        "volume_h24_usd": _f((a.get("volume_usd") or {}).get("h24")),
        "price_change_h24": _f((pa.get("price_change_percentage") or {}).get("h24")),
        "price_change_h6": _f((pa.get("price_change_percentage") or {}).get("h6")),
        "price_change_h1": _f((pa.get("price_change_percentage") or {}).get("h1")),
        "buys_h24": _f((pa.get("transactions") or {}).get("h24", {}).get("buys")),
        "sells_h24": _f((pa.get("transactions") or {}).get("h24", {}).get("sells")),
        "unique_traders_h24": _int_or_zero((pa.get("transactions") or {}).get("h24", {}).get("buyers"))
                                  + _int_or_zero((pa.get("transactions") or {}).get("h24", {}).get("sells")),
        "pool_created_at": pa.get("pool_created_at"),
        "pool_age_hours": _pool_age_hours(pa.get("pool_created_at")),
        "coingecko_coin_id": a.get("coingecko_coin_id"),
        "holder_count": None,
        "top10_share_pct": None,
    }
    if data["pool_address"]:
        p = gt.pool(data["pool_address"])
        if p and isinstance(p.get("data"), dict):
            pattrs = p["data"].get("attributes", {}) or {}
            locked = pattrs.get("locked_liquidity_percentage")
            data["locked_liquidity_pct"] = _f(locked) if locked is not None else None
    auth = rpc.mint_authorities(mint)
    if auth is None:
        data["mint_authority"] = "?"
        data["freeze_authority"] = "?"
        print("[token] WARNING: Solana RPC could not read the mint — authorities UNVERIFIED")
    else:
        data["mint_authority"] = auth.get("mint_authority")
        data["freeze_authority"] = auth.get("freeze_authority")
    median_h24, comparables, cat_note = category_context(cg)
    data["comparables"] = comparables
    res = score_token(data, category_median_h24=median_h24)
    path = write_memo(cfg.output_dir, data, res, scan_time, cat_note)
    print(f"[token] {data['symbol']} — {res.total:.1f}/100 {res.verdict}")
    if res.vetoes:
        print(f"[token] REJECTED: {'; '.join(res.vetoes)}")
    print(f"[token] memo: {path}")
    return 0


def do_watch(cfg, wallet):
    if not is_valid_mint(wallet):
        print(f"[watch] invalid wallet address (expected 32-44 char base58): {wallet!r}")
        return 2
    rpc = SolanaRpc(cfg.solana_rpc_url, cfg.request_timeout_s)
    gt = GeckoTerminalClient(cfg)
    balances = rpc.wallet_token_balances(wallet)
    if not balances:
        print(f"[watch] no token balances found for {wallet} (or RPC unavailable)")
        return 1
    print(f"[watch] {wallet}: {len(balances)} token accounts")
    # Batch price lookups in chunks of <=30 mints (GeckoTerminal batch
    # limit) and only for valid mints (L-04).
    mints = [b["mint"] for b in balances if is_valid_mint(b.get("mint"))]
    prices = {}
    for i in range(0, len(mints), 30):
        resp = gt.tokens_multi(mints[i:i + 30])
        if resp and isinstance(resp.get("data"), list):
            for tok in resp["data"]:
                a = tok.get("attributes", {}) or {}
                prices[a.get("address", "")] = (_f(a.get("price_usd")), a.get("symbol"))
    total = 0.0
    for b in balances:
        price, sym = prices.get(b["mint"], (0.0, "?"))
        value = (b["ui_amount"] or 0) * price
        total += value
        print(f"  {sym or b['mint'][:8]}  {b['ui_amount']:,.4g}  @ ${price:,.6g}  = ${value:,.2f}")
    print(f"[watch] estimated total value: ${total:,.2f} (GeckoTerminal prices)")
    return 0


def main(argv=None):
    load_dotenv()
    parser = argparse.ArgumentParser(prog="scout.run", description="Longtail Scout — Solana long-tail due-diligence agent")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--scan", action="store_true", help="one scan -> out/watchlist.md + out/watchlist.json")
    group.add_argument("--token", metavar="MINT", help="due-diligence memo for one token mint")
    group.add_argument("--watch", metavar="WALLET", help="wallet watch (holdings by GeckoTerminal price)")
    args = parser.parse_args(argv)

    cfg = Config.from_env()
    print(f"[scout] CoinGecko key: {'set (Analyst limits)' if cfg.has_key else 'not set (public tier, keyless)'}")
    if args.scan:
        return do_scan(cfg)
    if args.token:
        return do_token(cfg, args.token)
    return do_watch(cfg, args.watch)


if __name__ == "__main__":
    sys.exit(main())
