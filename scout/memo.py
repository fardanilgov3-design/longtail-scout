"""Per-token due-diligence memo writer (markdown).

Every figure links to its CoinGecko / GeckoTerminal source page, per the
hackathon brief. "Data by CoinGecko" attribution appears on every memo.
Nothing is invented: figures that could not be obtained are written as
"not available" with the reason.
"""
import math
import os
from datetime import datetime, timezone

from .config import is_valid_mint
from .score import WEIGHTS

GT_TOKEN_URL = "https://www.geckoterminal.com/solana/pools/{pool}"
GT_POOL_URL = "https://www.geckoterminal.com/solana/pools/{pool}"
CG_COIN_URL = "https://www.coingecko.com/en/coins/{coin_id}"
SOLSCAN_URL = "https://solscan.io/token/{mint}"


def _usd(value, default="n/a"):
    if value is None:
        return default
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(v):  # NaN/inf from untrusted API data (M-02)
        return default
    if v >= 1_000_000:
        return f"${v:,.0f}"
    if v >= 1:
        return f"${v:,.2f}"
    return f"${v:.6g}"


def _pct(value, default="n/a"):
    if value is None:
        return default
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(v):  # NaN/inf from untrusted API data (M-02)
        return default
    return f"{v:+.1f}%"


def _esc(value):
    """Escape Markdown metacharacters in untrusted API strings (token
    names/symbols, veto/warning text) so they cannot break tables or
    inject links (L-02)."""
    if value is None:
        return ""
    text = str(value).replace("\n", " ").replace("\r", " ")
    # Backslash FIRST: escaping it last would double-escape the
    # backslashes just added for the other characters.
    for ch in ("\\", "|", "[", "]", "(", ")", "`"):
        text = text.replace(ch, "\\" + ch)
    return text


def _link(text, url):
    return f"[{text}]({url})"


def render_memo(data, result, scan_time, category_note=""):
    """Render the full memo markdown for one scored token.

    data: enriched token dict (same shape as scout.score.score_token input,
    plus optional 'pool_url'/'token_url' overrides and 'comparables' list).
    result: ScoreResult from scout.score.
    scan_time: datetime of the scan (UTC).
    """
    pool = data.get("pool_address", "")
    mint = data.get("mint", "")
    coin_id = data.get("coingecko_coin_id")
    pool_url = GT_POOL_URL.format(pool=pool) if pool else "https://www.geckoterminal.com/solana"
    token_page = f"https://www.geckoterminal.com/solana/tokens/{mint}" if mint else pool_url
    solscan = SOLSCAN_URL.format(mint=mint) if mint else ""
    coin_url = CG_COIN_URL.format(coin_id=coin_id) if coin_id else None
    ts = scan_time.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = []
    lines.append(f"# {_esc(data.get('name', '?'))} ({_esc(data.get('symbol', '?'))}) — due-diligence memo")
    lines.append("")
    lines.append(f"**Verdict: {result.verdict}** · **Score: {result.total:.1f} / 100**"
                 + (" · **REJECTED**" if result.rejected else ""))
    lines.append(f"Scanned {ts} · Mint `{mint}` · Pool `{pool}`")
    lines.append("")
    if result.vetoes:
        lines.append("## ⛔ Red flags (veto)")
        lines.append("")
        for v in result.vetoes:
            # Veto text interpolates the mint authority address from RPC
            # data — escape it (L-02).
            lines.append(f"- {_esc(v)}")
        lines.append("")
        lines.append("This token is **REJECTED** and is not ranked on the watchlist.")
        lines.append("")
    if result.warnings:
        lines.append("## ⚠️ Warnings")
        lines.append("")
        for w in result.warnings:
            # Warnings are fixed template strings from check_warnings()
            # (no API interpolation), so they are rendered as-is.
            lines.append(f"- {w}")
        lines.append("")

    lines.append("## Score breakdown")
    lines.append("")
    lines.append("| Sub-score | Weight used | Score |")
    lines.append("|---|---|---|")
    for key in ("liquidity", "momentum", "holder", "security", "novelty"):
        w = result.weights_used.get(key)
        s = result.subscores.get(key)
        w_txt = f"{w:.2f}" if w is not None else "—"
        s_txt = f"{s:.1f}" if s is not None else "unavailable — not scored"
        lines.append(f"| {key.capitalize()} | {w_txt} | {s_txt} |")
    lines.append("")
    if not result.holder_available:
        lines.append(
            "> **Holder health: unavailable — not scored.** No reliable keyless "
            "holder source exists (GeckoTerminal has no holder endpoint; the "
            "public Solana RPC rate-limits `getTokenLargestAccounts`). Its 20 "
            "points were redistributed proportionally across the other four "
            "sub-scores (each weight ÷ 0.80). Nothing was invented. With the "
            "free Analyst key (claim by 12 Dec 2026), CoinGecko top-holders "
            "data would fill this sub-score."
        )
        lines.append("")
    lines.append(f"**Total: {result.total:.1f} / 100** "
                 f"(weights: {', '.join(f'{k} {v:g}' for k, v in result.weights_used.items())})")
    lines.append("")

    lines.append("## Key figures")
    lines.append("")
    liq = data.get("liquidity_usd")
    lines.append(f"- Price: {_link(_usd(data.get('price_usd')), token_page)}")
    lines.append(f"- Liquidity: {_link(_usd(liq), pool_url)}")
    lines.append(f"- FDV: {_link(_usd(data.get('fdv_usd')), token_page)}"
                 + (f" · Market cap: {_usd(data.get('market_cap_usd'))}" if data.get("market_cap_usd") else " · Market cap: n/a"))
    lines.append(f"- 24h volume: {_link(_usd(data.get('volume_h24_usd')), pool_url)}")
    lines.append(f"- 24h change: {_link(_pct(data.get('price_change_h24')), pool_url)}"
                 f" · 6h: {_pct(data.get('price_change_h6'))} · 1h: {_pct(data.get('price_change_h1'))}")
    buys = data.get("buys_h24")
    sells = data.get("sells_h24")
    if buys is not None or sells is not None:
        lines.append(f"- 24h trades: {int(buys or 0):,} buys / {int(sells or 0):,} sells"
                     f" · unique traders: {data.get('unique_traders_h24', 'n/a')}")
    age_h = data.get("pool_age_hours")
    if age_h is not None:
        age_txt = f"{age_h:.1f} hours" if age_h < 48 else f"{age_h / 24:.1f} days"
        lines.append(f"- Pool age: {age_txt} (created {_link(str(data.get('pool_created_at', '')), pool_url)}) · DEX: {data.get('dex', 'n/a')}")
    locked = data.get("locked_liquidity_pct")
    if locked is None:
        lines.append("- Locked liquidity: not reported")
    else:
        try:
            lines.append(f"- Locked liquidity: {float(locked):.1f}%")
        except (TypeError, ValueError):
            lines.append("- Locked liquidity: not reported")
    mint_auth = data.get("mint_authority")
    freeze_auth = data.get("freeze_authority")
    def _auth(a):
        if a is None:
            return "revoked ✅"
        if a == "?":
            return "UNVERIFIED"
        return f"live (`{a}`)"
    lines.append(f"- Mint authority: {_auth(mint_auth)} · Freeze authority: {_auth(freeze_auth)}"
                 + (f" — {_link('verify on Solscan', solscan)}" if solscan else ""))
    if coin_id:
        lines.append(f"- CoinGecko coin page: {_link(coin_id, coin_url)}")
    else:
        lines.append("- CoinGecko coin page: not indexed yet")
    lines.append("")

    comparables = data.get("comparables") or []
    if comparables:
        lines.append("## Same-category comparables")
        lines.append("")
        if category_note:
            lines.append(category_note)
            lines.append("")
        lines.append("| Token | Market cap | 24h volume | 24h change |")
        lines.append("|---|---|---|---|")
        for c in comparables[:5]:
            cid = c.get("id", "")
            c_url = CG_COIN_URL.format(coin_id=cid) if cid else ""
            name = _link(_esc(c.get("name", "?")), c_url) if c_url else _esc(c.get("name", "?"))
            lines.append(f"| {name} | {_usd(c.get('market_cap'))} | {_usd(c.get('total_volume'))} | {_pct(c.get('price_change_percentage_24h'))} |")
        lines.append("")

    lines.append("## Sources")
    lines.append("")
    lines.append(f"- Pool & token data: {_link('GeckoTerminal pool page', pool_url)}")
    if coin_url:
        lines.append(f"- Coin page: {_link('CoinGecko', coin_url)}")
    if solscan:
        lines.append(f"- Mint account: {_link('Solscan', solscan)}")
    lines.append(f"- Scan run: {ts}")
    lines.append("")
    lines.append("*Data by CoinGecko. This is a heuristic screen, not investment advice.*")
    lines.append("")
    return "\n".join(lines)


def write_memo(out_dir, data, result, scan_time, category_note=""):
    """Write out/memos/<mint>.md; returns the path written.

    The mint is validated (M-01) and the resolved path is asserted to
    stay inside memos/ — a crafted mint from API/CLI data can never
    write outside the memo directory.
    """
    mint = data.get("mint", "")
    if not is_valid_mint(mint):
        raise ValueError(f"refusing to write memo for invalid mint: {mint!r}")
    memos_dir = os.path.realpath(os.path.join(out_dir, "memos"))
    os.makedirs(memos_dir, exist_ok=True)
    path = os.path.realpath(os.path.join(memos_dir, f"{mint}.md"))
    if os.path.commonpath([path, memos_dir]) != memos_dir:
        raise ValueError(f"memo path escapes memos dir: {path}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render_memo(data, result, scan_time, category_note))
    return path
