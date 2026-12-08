# Longtail Scout — Autonomous Due-Diligence Agent for Solana's Long Tail

**Hackathon:** Superteam Earn × CoinGecko — Long Tail: AI Agents with CoinGecko Data
**Track:** AI Agents · **Build window:** 1–15 Dec 2026 · **Status:** core agent complete — live scans running (started 8 Dec 2026)

Longtail Scout is an autonomous agent that scans Solana's long tail, runs
due-diligence on every candidate, and publishes a ranked watchlist with a
transparent score and a per-token memo in which **every figure links back to
the data behind it**. It acts on its own — no human in the loop — and every
decision it makes is rule-based, logged, and reproducible.

> Built from scratch for this hackathon (8–14 Dec 2026). Not a resubmission
> of any earlier project.

## Live results (latest scan: 8 Dec 2026, 21:30 WIB / 14:30 UTC, keyless)

10 pools scanned (5 trending + 5 new) → **5 ranked, 5 rejected**.
Weights used (holder unavailable): Liquidity 31.25, Momentum 25.00,
Security 31.25, Novelty 12.50.

| # | Token | Score | Verdict | Liquidity | 24h change |
|---|---|---|---|---|---|
| 1 | SANTAHAT | 93.4 | WATCH | $20,647 | +757.5% |
| 2 | Poppy | 91.3 | WATCH | $23,485 | +1135.4% |
| 3 | BITCOINER | 75.6 | WATCH | $19,813 | −57.8% |
| 4 | Blip | 71.3 | WATCH | $28,180 | −54.6% |
| 5 | CLAUDIA | 69.6 | NEUTRAL | $342,038 | +6.5% |

All 5 rejected tokens hit the same veto: pool younger than 1h with no
liquidity-lock signal. **Mint & freeze authority was verified live via
Solana RPC for every ranked token — all revoked** (Security sub-score
100.0). Full watchlist, per-token memos and the first scan report:
`out/watchlist.md`, `out/memos/`, `docs/SCAN-20261208.md`.
An earlier scan the same morning (08:35 WIB) ranked 6 and rejected 4,
with the same veto pattern and RPC then unreachable — see
`docs/SCAN-20261208.md` §4.

## The problem

Solana mints thousands of new tokens a week. Most are noise; a few are real
opportunities; some are outright traps (live mint authority, thin liquidity,
concentrated holders). A human cannot read them all. Existing screeners show
numbers but don't *judge* — they don't combine liquidity, holder health,
security flags and momentum into one defensible answer, and they don't show
their work.

## What the agent does

1. **SCAN** — pulls trending pools and new pools on Solana from CoinGecko
   onchain data (GeckoTerminal-compatible endpoints), plus trending tokens.
2. **ENRICH** — for each candidate gathers price, liquidity, FDV/market cap,
   24h volume & change, pool age, holder count & top-holder concentration,
   and verifies mint/freeze authority live against Solana RPC.
3. **SCORE** — transparent 0–100 score from five sub-scores (see below).
   Red flags (e.g. live mint authority with low liquidity) veto a token
   outright instead of just lowering its score.
4. **MEMO** — writes a short memo per token: verdict, score breakdown,
   key figures, red flags, same-category comparables. Every figure links
   to its CoinGecko / GeckoTerminal source page.
5. **WATCHLIST** — publishes a ranked daily watchlist (`watchlist.md` +
   `watchlist.json`) and flags threshold crossings (new entry, score jump,
   fresh red flag) as alerts.

## Scoring model (transparent, no black box)

| Sub-score | Weight | Inputs (all from CoinGecko) |
|---|---|---|
| Liquidity | 25 | USD liquidity, liquidity/FDV ratio, 24h volume |
| Momentum | 20 | 24h/7d price change vs category median, volume trend |
| Holder health | 20 | Holder count, top-10 holder share, holder growth |
| Security | 25 | Mint/freeze authority (Solana RPC), honeypot flags, pool age |
| Novelty | 10 | Pool age, new-pool signal, category freshness |

Red-flag vetoes: live mint authority + liquidity < $10k; top-10 holders > 80%
(when holder data is available via Analyst key); honeypot / cannot-sell
flag; pool younger than 1h with no liquidity lock signal. A vetoed token is
listed as **REJECTED** with reasons, never ranked.

**Holder data gap (verified 8 Dec):** no reliable keyless holder source
exists. Without the Analyst key, Holder health is shown as "unavailable —
not scored" and its 20 points are redistributed proportionally across the
other four sub-scores, stated in every output. Nothing is invented.

*This is a heuristic screen, not investment advice. Scores are relative
rankings inside one scan, not predictions.*

## How CoinGecko API is used

CoinGecko data is the core of the product — every score input and every
figure in every memo comes from CoinGecko API / GeckoTerminal onchain
endpoints. Verified live 8 Dec 2026 (see
`docs/endpoint-research-20261208.md`):

**Keyless (public tier, works today):**
- GeckoTerminal `GET /networks/solana/trending_pools` & `new_pools` — scan input
- GeckoTerminal `GET /networks/solana/tokens/{address}` & `/tokens/multi` — price, FDV, liquidity
- GeckoTerminal `GET /networks/solana/tokens/{address}/info` — metadata, socials
- GeckoTerminal `GET /networks/solana/pools/{address}` — pool detail incl. `locked_liquidity_percentage`
- GeckoTerminal pool `ohlcv/hour` & `trades` — momentum & activity
- CoinGecko `GET /coins/markets?category=` — category comparables
- CoinGecko `GET /search/trending`, `/coins/{id}/market_chart` — context

**Analyst plan (unlocked by the free hackathon key, claim by 12 Dec):**
- `GET /onchain/pools/megafilter` — rule-based pool screening
- `GET /onchain/networks/solana/tokens/{address}/top_holders` — holder concentration

**Known gap, handled honestly:** no reliable keyless source for holder
concentration exists (GeckoTerminal has no holder endpoint; Solana RPC
`getTokenLargestAccounts` is persistently rate-limited on the public
endpoint). Until the Analyst key is claimed, the Holder-health sub-score is
shown as **"unavailable — not scored"** and its weight is redistributed
transparently, never invented. The agent never fabricates a figure.

Works keyless on the public tier (slower, polite polling) and upgrades
automatically to Analyst limits when `COINGECKO_API_KEY` is set. No key is
ever committed; see `.env.example`. Data is attributed wherever shown,
following the CoinGecko attribution guide ("Data by CoinGecko").

## How Solana is used

- **All scanned assets are Solana onchain tokens and pools** (`network=solana`).
- **Mint & freeze authority are verified live via Solana RPC**
  (`https://api.mainnet-beta.solana.com`, `getAccountInfo` with
  `jsonParsed`) — the agent reads the mint account itself instead of
  trusting a third-party flag. Verified live 8 Dec 2026, 21:30 WIB: all
  5 ranked tokens had mint **and** freeze authority revoked (Security
  sub-score 100.0). When the RPC is unreachable, authorities are marked
  UNVERIFIED and Security is capped at 30 — never assumed safe.
- **Wallet watch (optional):** give the agent a Solana wallet address and it
  tracks that wallet's holdings (RPC balances × CoinGecko prices) and flags
  concentration drift.
- No transaction is ever signed and no funds ever move — the agent is
  read-only by design.

## Quick start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # optional: add COINGECKO_API_KEY for Analyst limits
python3 -m scout.run --scan            # one scan → watchlist.md + watchlist.json
python3 -m scout.run --token <mint>    # due-diligence memo for one token
python3 -m scout.run --watch 0x...     # wallet watch (optional)
```

Requires Python 3.11+. No other setup. Rate limits are handled internally
(public tier: slow, polite polling; Analyst key: faster).

> **Venv note:** on systems where `python3 -m venv` fails with a missing
> `ensurepip`, use `python3 -m venv --without-pip .venv`, then install
> pip with `get-pip.py` (`curl -sS https://bootstrap.pypa.io/get-pip.py
> | python3`) and run `pip install -r requirements.txt`. Verified with
> Python 3.12.3 + requests 2.34.2.

## Security

Read-only security audit (8 Dec 2026): `SECURITY-AUDIT-20261208.md`.
Two Medium findings (unvalidated mint → memo filename; NaN/inf from API
data bypassing vetoes) were fixed the same night and covered by
regression tests — `tests/test_security_fixes.py` (6/6 pass, stdlib only,
no network). Post-fix verdict: **PASS (pre-submit gate)**. The agent
never signs transactions, never reads credentials from disk beyond
`.env`, and never logs an API key value.

## Outputs

- `out/watchlist.md` — ranked daily watchlist with scores, verdicts, links
- `out/watchlist.json` — machine-readable watchlist (same run)
- `out/memos/<mint>.md` — per-token memo
- `out/alerts.md` — threshold crossings vs the previous run

## Demo video

`docs/demo/` — script + 3-minute demo video (link added at submission).

**Demo (1:41, recorded 8 Dec 2026):** [`docs/demo/longtail-scout-demo.mp4`](docs/demo/longtail-scout-demo.mp4) — 1920×1080 30fps, narrated in English (Piper neural TTS). It walks through a live scan (terminal), the ranked watchlist, one token memo, and the scoring model — every number from the 8 Dec 21:30 WIB scan. Script: [`docs/demo/demo-script.md`](docs/demo/demo-script.md).

## Screenshots

All from the live scan on 8 Dec 2026, 21:30 WIB (5 ranked, 5 rejected):

![Daily watchlist](docs/screenshots/watchlist.png)

![Due-diligence memo (SANTAHAT, 93.4)](docs/screenshots/memo.png)

![Live scan terminal output](docs/screenshots/terminal.png)

![Scoring model](docs/screenshots/scoring.png)

## Diferensiasi vs ide starter resmi (dicatat dari riset 8 Des)
Dua dari 5 ide starter di listing (ide #1 token due-diligence agent bermemo
tertaut; ide #4 new-pool scout) dekat dengan konsep kami, dan resep Builder
Kit track ini bernama "24/7 market agent". Pembeda Longtail Scout:
(a) skor 0–100 transparan berbobot dengan red-flag veto, bukan sekadar memo;
(b) red-flag engine independen dari Solana RPC (mint/freeze authority dibaca
langsung dari chain); (c) komparasi kategori sistematis; (d) arsitektur
keyless-first + jalan otonom terjadwal + alert. Detail: `docs/endpoint-research-20261208.md` §5–6.

## Attribution

Market and onchain data by **CoinGecko** — https://www.coingecko.com/en/api.
"Data by CoinGecko" appears on every rendered output.

## License

MIT. Built during the Long Tail hackathon, 8–14 Dec 2026.
