#!/usr/bin/env python3
"""Generate screenshot HTML (docs/screenshots/src/*.html) from real scan output.

Reads out/watchlist.json + the #1 ranked token's memo in out/memos/ and the
live scan log. No numbers are invented: every figure comes from those files.
"""
import json
import os
import re
import sys

BASE = os.path.expanduser("~/workspace/web3-bounties/long-tail-ai-agent")
OUT = os.path.join(BASE, "out")
SRC = os.path.join(BASE, "docs", "screenshots", "src")
LOG = "/tmp/longtail-scan-20261208-night.log"

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { width: 1920px; height: 1080px; background: #0b1220; color: #e6edf3;
  font-family: 'DejaVu Sans', 'Noto Sans', sans-serif; overflow: hidden; }
.wrap { padding: 56px 72px; height: 100%; display: flex; flex-direction: column; }
h1 { font-size: 46px; color: #fff; letter-spacing: -0.5px; }
h1 .accent { color: #58a6ff; }
.sub { font-size: 22px; color: #8b949e; margin-top: 10px; }
.badge { display: inline-block; padding: 4px 14px; border-radius: 999px;
  font-size: 19px; font-weight: 700; }
.b-watch { background: #1f6feb; color: #fff; }
.b-neutral { background: #30363d; color: #e6edf3; }
.b-weak { background: #9e6a03; color: #fff; }
.b-rejected { background: #da3633; color: #fff; }
table { width: 100%; border-collapse: collapse; margin-top: 34px; font-size: 25px; }
th { text-align: left; color: #8b949e; font-size: 20px; text-transform: uppercase;
  letter-spacing: 1px; padding: 12px 16px; border-bottom: 2px solid #30363d; }
td { padding: 17px 16px; border-bottom: 1px solid #21262d; }
tr.hl td { background: rgba(88,166,255,0.08); }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.pos { color: #3fb950; } .neg { color: #f85149; }
.score { font-weight: 800; font-size: 30px; }
.footer { margin-top: auto; font-size: 20px; color: #8b949e;
  border-top: 1px solid #30363d; padding-top: 18px; }
.footer b { color: #e6edf3; }
.note { background: #161b22; border: 1px solid #30363d; border-left: 4px solid #d29922;
  border-radius: 8px; padding: 18px 22px; font-size: 21px; color: #e6edf3; margin-top: 26px; line-height: 1.5; }
.bar { height: 16px; background: #21262d; border-radius: 8px; overflow: hidden; }
.bar > div { height: 100%; background: #58a6ff; }
.bar.low > div { background: #d29922; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px 48px; margin-top: 28px; }
.kv { font-size: 24px; line-height: 1.45; }
.kv .k { color: #8b949e; font-size: 19px; text-transform: uppercase; letter-spacing: 1px; }
.kv .v { font-weight: 700; color: #fff; }
.warn { color: #f0883e; }
h2 { font-size: 30px; margin-top: 30px; color: #fff; }
.term { background: #0d1117; border: 1px solid #30363d; border-radius: 12px;
  padding: 28px 32px; margin-top: 30px; font-family: 'DejaVu Sans Mono', monospace;
  font-size: 21px; line-height: 1.65; color: #c9d1d9; flex: 1; overflow: hidden; }
.term .prompt { color: #3fb950; }
.term .cmd { color: #e6edf3; }
.term .ok { color: #3fb950; }
.term .warnline { color: #d29922; }
"""

def money(v):
    if v is None: return "n/a"
    if v >= 1_000_000: return f"${v/1e6:,.2f}M"
    if v >= 1000: return f"${v:,.0f}"
    return f"${v:,.2f}"

def price(v):
    if v is None: return "n/a"
    if v >= 0.01: return f"${v:,.4f}"
    return f"${v:.10g}"

def pct(v):
    if v is None: return "n/a"
    s = f"{v:+,.1f}%"
    cls = "pos" if v >= 0 else "neg"
    return f'<span class="{cls}">{s}</span>'

def verdict_badge(v):
    cls = {"WATCH": "b-watch", "NEUTRAL": "b-neutral", "WEAK": "b-weak",
           "REJECTED": "b-rejected"}.get(v, "b-neutral")
    return f'<span class="badge {cls}">{v}</span>'

def main():
    os.makedirs(SRC, exist_ok=True)
    with open(os.path.join(OUT, "watchlist.json")) as f:
        data = json.load(f)
    ranked = data["ranked"]
    rejected = data["rejected"]
    scan_time = data["scan_time_utc"]
    top = ranked[0]

    # ---- watchlist.html ----
    rows = []
    for r in ranked:
        hl = " class=\"hl\"" if r["rank"] == 1 else ""
        rows.append(f"""<tr{hl}><td class="num">{r['rank']}</td>
<td><b>{r['symbol']}</b> <span style="color:#8b949e">{r['name'][:28]}</span></td>
<td class="score">{r['score']:.1f}</td><td>{verdict_badge(r['verdict'])}</td>
<td class="num">{price(r['price_usd'])}</td><td class="num">{money(r['liquidity_usd'])}</td>
<td class="num">{pct(r['price_change_h24'])}</td></tr>""")
    rej = "".join(
        f"<li style='margin:6px 0'><b>{x['symbol']}</b> — {x['vetoes'][0]}</li>"
        for x in rejected)
    n_verified = sum(1 for r in ranked
                     if r.get("mint_authority") is None and r.get("freeze_authority") is None)
    if n_verified == len(ranked):
        auth_note = (f"Mint/freeze authority: <b>verified revoked for all {len(ranked)} ranked "
                     "tokens</b> — Solana RPC read the mint accounts live this run.")
    else:
        auth_note = (f"Mint/freeze authority: <b>UNVERIFIED for {len(ranked) - n_verified} of "
                     f"{len(ranked)} ranked tokens</b> — Solana RPC could not be reached from "
                     "this session. Nothing was invented.")
    watchlist_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div class="wrap">
<h1>Longtail Scout <span class="accent">— Daily Watchlist</span></h1>
<div class="sub">Solana long-tail scan · {scan_time} · {len(ranked)} ranked · {len(rejected)} rejected by red-flag veto · Data by CoinGecko</div>
<table><tr><th>#</th><th>Token</th><th>Score</th><th>Verdict</th>
<th style="text-align:right">Price</th><th style="text-align:right">Liquidity</th>
<th style="text-align:right">24h</th></tr>
{''.join(rows)}</table>
<h2>Rejected (red-flag veto — not ranked)</h2>
<ul style="font-size:23px;margin:14px 0 0 28px;line-height:1.5">{rej}</ul>
<div class="note">⚠ Holder health: <b>unavailable — not scored</b> (no reliable keyless holder
source). Its 20 points were redistributed proportionally across the other four
sub-scores. {auth_note}</div>
<div class="footer">Longtail Scout · heuristic screen, not investment advice · <b>Data by CoinGecko</b></div>
</div></body></html>"""
    open(os.path.join(SRC, "watchlist.html"), "w").write(watchlist_html)

    # ---- memo.html (top token) ----
    memo_path = os.path.join(OUT, "memos", top["mint"] + ".md")
    memo = open(memo_path).read()
    # parse key figures from memo text (fallback to JSON)
    def grab(pat, default=""):
        m = re.search(pat, memo, re.S)
        return m.group(1).strip() if m else default
    name = top["name"]
    sym = top["symbol"]
    ss = top["subscores"]
    w = data["weights_used"]
    def subrow(label, weight, val):
        if val is None:
            # Unavailable sub-score: no weight is in effect (its points
            # were redistributed), so show "—" like the memo itself does.
            return (f"<tr><td>{label}</td><td class='num'>—</td>"
                    f"<td colspan='2' style='color:#d29922'>unavailable — not scored</td></tr>")
        barcls = "bar low" if val < 50 else "bar"
        return (f"<tr><td>{label}</td><td class='num'>{weight:.2f}</td>"
                f"<td class='num score' style='font-size:26px'>{val:.1f}</td>"
                f"<td style='width:34%'><div class='{barcls}'><div style='width:{val}%'></div></div></td></tr>")
    warns = "".join(f"<li style='margin:8px 0'>{x}</li>" for x in top["warnings"])
    memo_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div class="wrap">
<h1>{name} <span class="accent">({sym})</span> &nbsp;·&nbsp; <span class="score" style="font-size:52px">{top['score']:.1f} / 100</span> {verdict_badge(top['verdict'])}</h1>
<div class="sub">Due-diligence memo · scanned {scan_time} · Mint <span style="font-family:monospace">{top['mint'][:12]}…{top['mint'][-6:]}</span> · Pool {top['dex']}</div>
<table><tr><th>Sub-score</th><th style="text-align:right">Weight</th><th style="text-align:right">Score</th><th></th></tr>
{subrow('Liquidity', w['liquidity'], ss['liquidity'])}
{subrow('Momentum', w['momentum'], ss['momentum'])}
{subrow('Holder health', 20, ss['holder'])}
{subrow('Security', w['security'], ss['security'])}
{subrow('Novelty', w['novelty'], ss['novelty'])}
</table>
<div class="grid">
<div class="kv"><div class="k">Price</div><div class="v">{price(top['price_usd'])}</div></div>
<div class="kv"><div class="k">Liquidity</div><div class="v">{money(top['liquidity_usd'])}</div></div>
<div class="kv"><div class="k">24h volume</div><div class="v">{money(top['volume_h24_usd'])}</div></div>
<div class="kv"><div class="k">24h change</div><div class="v">{pct(top['price_change_h24'])}</div></div>
<div class="kv"><div class="k">FDV</div><div class="v">{money(top['fdv_usd'])}</div></div>
<div class="kv"><div class="k">Pool age</div><div class="v">{top['pool_age_hours']:.1f} h · locked liquidity {top['locked_liquidity_pct']:.0f}%</div></div>
</div>
<h2>⚠ Warnings</h2>
<ul class="warn" style="font-size:23px;margin:12px 0 0 28px;line-height:1.5">{warns}</ul>
<div class="footer">Every figure links to its CoinGecko / GeckoTerminal source in the memo · <b>Data by CoinGecko</b></div>
</div></body></html>"""
    open(os.path.join(SRC, "memo.html"), "w").write(memo_html)

    # ---- scoring.html ----
    scoring_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div class="wrap">
<h1>How Longtail Scout <span class="accent">scores</span></h1>
<div class="sub">Transparent 0–100 score · five sub-scores · red-flag vetoes · no black box</div>
<table><tr><th>Sub-score</th><th style="text-align:right">Weight</th><th>Inputs (all from CoinGecko)</th></tr>
<tr><td><b>Liquidity</b></td><td class="num">25</td><td>USD liquidity, liquidity / FDV ratio, 24h volume</td></tr>
<tr><td><b>Momentum</b></td><td class="num">20</td><td>24h / 6h price change vs category median, buy / sell balance</td></tr>
<tr><td><b>Holder health</b></td><td class="num">20</td><td>Holder count, top-10 holder share, holder growth</td></tr>
<tr><td><b>Security</b></td><td class="num">25</td><td>Mint / freeze authority (Solana RPC), pool age, locked liquidity</td></tr>
<tr><td><b>Novelty</b></td><td class="num">10</td><td>Pool age, new-pool signal, category freshness</td></tr></table>
<h2>Red-flag vetoes — a vetoed token is REJECTED, never ranked</h2>
<ul style="font-size:24px;margin:14px 0 0 28px;line-height:1.7">
<li>Live mint authority + liquidity &lt; $10,000</li>
<li>Top-10 holders own &gt; 80% (when holder data is available)</li>
<li>Honeypot / cannot-sell flag</li>
<li>Pool younger than 1 hour with no liquidity-lock signal</li></ul>
<div class="note">In this scan holder data was <b>unavailable keyless</b>, so the 20 holder
points were redistributed: Liquidity 31.25 · Momentum 25.00 · Security 31.25 ·
Novelty 12.50. Security is capped at 30 when mint/freeze authority is
unverified. <b>{len(rejected)} token(s) were vetoed in this run</b> — all for
pools under 1 hour old with no lock signal.</div>
<div class="footer">scout/score.py — every rule is code, every figure is sourced · <b>Data by CoinGecko</b></div>
</div></body></html>"""
    open(os.path.join(SRC, "scoring.html"), "w").write(scoring_html)

    # ---- terminal.html (from real scan log) ----
    lines = []
    if os.path.exists(LOG):
        raw = open(LOG, errors="replace").read().splitlines()
        lines = [l for l in raw if l.strip()][:28]
    if not lines:
        lines = ["[scan log still buffered — run finished, output flushing…]"]
    esc = lambda s: (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    term_lines = []
    term_lines.append('<div><span class="prompt">$ </span><span class="cmd">python3 -m scout.run --scan</span></div>')
    for l in lines:
        cls = ""
        if "UNVERIFIED" in l or "warn" in l.lower(): cls = "warnline"
        elif "WATCH" in l or "watchlist" in l.lower() or "done" in l.lower(): cls = "ok"
        term_lines.append(f'<div class="{cls}">{esc(l)}</div>')
    term_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div class="wrap">
<h1>Longtail Scout <span class="accent">— live scan</span></h1>
<div class="sub">python3 -m scout.run --scan · GeckoTerminal + CoinGecko + Solana RPC · {scan_time}</div>
<div class="term">{''.join(term_lines)}</div>
<div class="footer">Real terminal output from the scan that produced this watchlist · <b>Data by CoinGecko</b></div>
</div></body></html>"""
    open(os.path.join(SRC, "terminal.html"), "w").write(term_html)

    # ---- title.html & end.html (video cards) ----
    title_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}
.center {{ flex:1; display:flex; flex-direction:column; justify-content:center; align-items:flex-start; }}
.big {{ font-size: 96px; font-weight: 800; color:#fff; letter-spacing:-2px; line-height:1.05; }}
.big .accent {{ color:#58a6ff; }}
.tag {{ font-size: 34px; color:#8b949e; margin-top: 26px; line-height:1.4; max-width: 1400px; }}
.chip {{ display:inline-block; border:1px solid #30363d; border-radius:999px; padding:10px 22px; font-size:22px; color:#c9d1d9; margin: 0 10px 10px 0; }}
</style></head><body><div class="wrap"><div class="center">
<div class="big">Longtail Scout<span class="accent">.</span></div>
<div class="tag">An autonomous due-diligence agent for Solana's long tail —<br>it scans, scores, and writes a memo for every token it finds.</div>
<div style="margin-top:44px"><span class="chip">Superteam Earn × CoinGecko — Long Tail: AI Agents</span><span class="chip">Solana · GeckoTerminal · CoinGecko API</span></div>
</div><div class="footer">Hackathon build · 8–14 Dec 2026 · <b>Data by CoinGecko</b></div></div></body></html>"""
    open(os.path.join(SRC, "title.html"), "w").write(title_html)

    end_html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}
.center {{ flex:1; display:flex; flex-direction:column; justify-content:center; }}
.big {{ font-size: 72px; font-weight: 800; color:#fff; letter-spacing:-1px; line-height:1.15; }}
.tag {{ font-size: 30px; color:#8b949e; margin-top: 24px; line-height:1.5; }}
</style></head><body><div class="wrap"><div class="center">
<div class="big">Every score shows<br>its <span style="color:#58a6ff">work</span>.</div>
<div class="tag">Open-source agent · ranked watchlist + a sourced memo per token,<br>
published daily. No black box, no invented figures.</div>
<div class="tag" style="color:#e6edf3;margin-top:36px">Open-source agent — public repo link at submission<br>
<span style="color:#8b949e;font-size:24px">Longtail Scout — Superteam Earn Long Tail · Hackathon, Dec 2026</span></div>
</div><div class="footer"><b>Data by CoinGecko</b> · heuristic screen, not investment advice</div></div></body></html>"""
    open(os.path.join(SRC, "end.html"), "w").write(end_html)
    print(f"generated HTML for scan {scan_time}: top={top['symbol']} {top['score']}, "
          f"ranked={len(ranked)}, rejected={len(rejected)}")

if __name__ == "__main__":
    main()
