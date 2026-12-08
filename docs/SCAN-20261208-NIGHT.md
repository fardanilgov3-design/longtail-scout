# Longtail Scout — Live Scan 2026-12-08, night (second real scan)

**Scan time:** 2026-12-08 14:30 UTC (21:30 WIB) · **Mode:** keyless (no CoinGecko
key) · **Command:** `.venv/bin/python -m scout.run --scan` (Python 3.12.3,
requests 2.34.2). This run used the code **after** the security-audit
remediation (mint validation, NaN/inf rejection, markdown escaping,
JSON-type guards) — see `SECURITY-AUDIT-20261208.md`.

**Outputs:** `out/watchlist.md`, `out/watchlist.json`, memos in `out/memos/`
(10 candidates: 5 ranked + 5 rejected). A re-check via
`--token 4it4auVMDWy5Bf4VhvYPhfV4LERvei5sTmyeKm5fj1Ru` (SANTAHAT) at
14:38 UTC gave the identical 93.4/100 WATCH.

## Result in one line

10 pools scanned (5 trending + 5 new) → **5 ranked, 5 rejected**.
Top pick: **SANTAHAT 93.4/100 (WATCH)**. Unlike the morning scan, **Solana
RPC worked in this session**: mint & freeze authority verified revoked
for every ranked token, so Security scored a full 100.0 instead of being
capped at 30.

## Ranked watchlist

Weights used (holder unavailable): Liquidity 31.25, Momentum 25.00,
Security 31.25, Novelty 12.50.

| # | Token | Score | Verdict | Liquidity | FDV | 24h vol | 24h chg | Pool age | Lock | Mint / Freeze |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | SANTAHAT | 93.4 | WATCH | $20,647 | $193,218 | $3,878,858 | +757.5% | 21.2 h | 100% | revoked / revoked |
| 2 | Poppy | 91.3 | WATCH | $23,485 | $284,710 | $2,909,841 | +1135.4% | 23.1 h | 100% | revoked / revoked |
| 3 | BITCOINER | 75.6 | WATCH | $19,813 | $132,489 | $779,478 | −57.8% | 37.5 h | 100% | revoked / revoked |
| 4 | Blip | 71.3 | WATCH | $28,180 | $168,708 | $607,232 | −54.6% | 50.1 h | 100% | revoked / revoked |
| 5 | CLAUDIA | 69.6 | NEUTRAL | $342,038 | $11,583,780 | $1,775,302 | +6.5% | 1500.8 h | 100% | revoked / revoked |

Sub-scores (Liquidity / Momentum / Holder / Security / Novelty):
- SANTAHAT 78.9 / 100.0 / n/a / 100.0 / 100.0
- Poppy 76.1 / 100.0 / n/a / 100.0 / 90.0
- BITCOINER 77.9 / 43.5 / n/a / 100.0 / 73.1
- Blip 79.0 / 42.6 / n/a / 100.0 / 37.8
- CLAUDIA 80.1 / 53.2 / n/a / 100.0 / 0.0 (pool ~62 days old: novelty 0)

Notes:
- CLAUDIA is the only ranked token with six-figure liquidity ($342k) and
  the oldest pool (~62 days); its low novelty is honest, not a bug.
- No scan issues were recorded (`issues: []` in `watchlist.json`).

## Rejected (red-flag veto — not ranked)

All five are the same veto: **pool < 1h old with no liquidity-lock signal**.

| Token | Pool age | Reason |
|---|---|---|
| FERSPE | 3 min | pool <1h, no lock signal |
| HDG | 3 min | pool <1h, no lock signal |
| CHRONOS | 4 min | pool <1h, no lock signal |
| $LOAD | 4 min | pool <1h, no lock signal |
| QDGOLD | 4 min | pool <1h, no lock signal |

## Endpoints used

- GeckoTerminal `GET /networks/solana/trending_pools` + `new_pools` (scan)
- GeckoTerminal `GET /networks/solana/tokens/multi/{10 mints}` (batch enrich)
- GeckoTerminal `GET /networks/solana/pools/{address}` × 10 (locked liquidity)
- CoinGecko `GET /coins/markets?category=solana-ecosystem` (comparables +
  category median, +0.0%)
- Solana RPC `POST getAccountInfo` × 10 — **all succeeded this session**

## Rate limits & transient failures

- **2× 429** from GeckoTerminal on pool-detail calls; the client backed off
  60s and retried once — both retries succeeded. Recorded in
  `watchlist.json` (`geckoterminal_rate_limited: true`).
- No CoinGecko 429. Throttle held at ≥3s between GeckoTerminal calls.

## Known gaps in this scan (honest, not hidden)

1. **Holder health: unavailable — not scored** (unchanged). No keyless
   holder source exists; the 20 points were redistributed proportionally
   (weights 31.25 / 25 / 31.25 / 12.5), stated in the watchlist, every
   memo, and the JSON. Still needs the Analyst key (claim by 12 Dec 2026)
   for CoinGecko top-holders.
2. **Morning vs night:** the morning scan (08:35 WIB, `docs/SCAN-20261208.md`)
   could not reach Solana RPC at all (egress block), so its Security
   scores were capped at 30 and its top score was 71.4. The night scan
   reached the RPC and verified revocations. Same agent, same rules —
   the difference is only which data was obtainable.
