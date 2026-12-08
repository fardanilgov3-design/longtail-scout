# Longtail Scout — demo video script

**Video:** `docs/demo/longtail-scout-demo.mp4` · 1920×1080, 30fps, H.264 + AAC
**Voice:** Piper `en_US-ryan-high` (local neural TTS) · **Language:** English
**Source scan:** 2026-12-08 14:30 UTC — 5 ranked, 5 rejected (see `out/watchlist.json`)
**Rule:** every number below is from that scan. No feature is claimed that the
agent does not have. Holder data is honestly unavailable keyless.

## Segment 1 — Title card (~5 s)

> Longtail Scout. An autonomous due-diligence agent for Solana's long tail.
> It scans, scores, and writes a memo for every token it finds.

## Segment 2 — Terminal scan (~25 s)

> Every run starts the same way. The agent pulls trending and new pools on
> Solana from GeckoTerminal, enriches each candidate with price, liquidity
> and volume, and verifies mint and freeze authority live against Solana RPC.
> This run hit two rate limits — the client backed off for sixty seconds and
> retried. No human in the loop: every decision is rule-based and logged.

## Segment 3 — Watchlist (~30 s)

> Here is the watchlist from the scan at 14:30 UTC on December 8th. Five
> tokens ranked, five rejected. Santa Hat leads at 93.4 out of 100 — a Watch
> verdict — with about twenty-one thousand dollars of liquidity and a
> 758 percent move in twenty-four hours. Poppy follows at 91.3. Four tokens
> score above seventy. Claudia, the biggest pool here, sits fifth at 69.6 —
> a Neutral.

## Segment 4 — Memo (~30 s)

> Every ranked token gets its own memo. Santa Hat scores 78.9 on liquidity,
> a perfect 100 on momentum, 100 on security — both mint and freeze authority
> are verified revoked — and 100 on novelty. Holder health is not scored: no
> reliable keyless holder source exists, so its twenty points are
> redistributed across the other four scores, and the memo says so. Nothing
> is invented.

## Segment 5 — Scoring model (~25 s)

> The model is transparent: five sub-scores, weighted, plus red-flag vetoes.
> A live mint authority with thin liquidity, top-ten holders above eighty
> percent, a honeypot flag, or a pool under one hour old with no locked
> liquidity — any of these rejects a token outright. In this scan, five tokens
> were vetoed, all brand-new pools with no lock signal.

## Segment 6 — End card (~10 s)

> Longtail Scout. Every score shows its work. Data by CoinGecko.
