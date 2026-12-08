"""Transparent 0-100 scoring for Longtail Scout.

Model (from README): five sub-scores, each 0-100, combined by weight.

    Liquidity     25   USD liquidity, liquidity/FDV ratio, 24h volume
    Momentum      20   24h/6h price change vs category median, buy/sell balance
    Holder health 20   holder count, top-10 holder share, holder growth
    Security      25   mint/freeze authority (Solana RPC), pool age, locked liquidity
    Novelty       10   pool age, new-pool signal

Red-flag vetoes (a vetoed token is REJECTED with reasons, never ranked):
    1. live mint authority + liquidity < $10k
    2. top-10 holders > 80% (only when holder data is available)
    3. honeypot / cannot-sell flag (no keyless source exists today, so this
       veto can only fire once an Analyst key unlocks the check — it is
       recorded as "not checkable keyless" until then, never assumed clean)
    4. pool younger than 1h with no liquidity-lock signal

Holder data gap (verified 8 Dec 2026): no reliable keyless holder source
exists. When holder data is unavailable, Holder health is reported as
"unavailable — not scored" and its 20 points are redistributed
proportionally across the other four sub-scores (each weight / 0.80),
stated in every output. Nothing is ever invented.

All inputs arrive as a plain dict built by scout.run from GeckoTerminal
pool/token data + Solana RPC authority checks. Missing numeric fields are
treated as 0 / unknown and lower the relevant sub-score — never as a
favourable default.
"""
import math
from dataclasses import dataclass, field

WEIGHTS = {
    "liquidity": 25,
    "momentum": 20,
    "holder": 20,
    "security": 25,
    "novelty": 10,
}

MIN_LIQUIDITY_FOR_LIVE_MINT_USD = 10_000
MAX_TOP10_SHARE_PCT = 80.0
MIN_POOL_AGE_HOURS_FOR_NO_LOCK = 1.0


@dataclass
class ScoreResult:
    mint: str
    symbol: str
    name: str
    subscores: dict  # name -> float 0-100, or None when not scored
    weights_used: dict  # name -> effective weight (sums to 100)
    total: float  # 0-100
    holder_available: bool
    vetoes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    verdict: str = ""  # WATCH / NEUTRAL / WEAK / AVOID / REJECTED

    @property
    def rejected(self) -> bool:
        return bool(self.vetoes)


def _f(value, default=0.0):
    """Best-effort float parse; strings like "123.45" are common in GT data.

    Non-finite values (NaN/inf, e.g. the strings "nan"/"inf" from an
    untrusted API response) are rejected and mapped to the default: a NaN
    liquidity must never bypass a veto or inflate a score (M-02).
    """
    if value is None:
        return default
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def _clamp(x, lo=0.0, hi=100.0):
    # NaN-safe: NaN compares False everywhere, so max/min would silently
    # return a bound (100.0) — map it to the low bound instead.
    if x != x:
        return lo
    return max(lo, min(hi, x))


def _log_scale(value, lo_usd=100.0, hi_usd=1_000_000.0):
    """0 at <= lo_usd, 100 at >= hi_usd, log-linear between."""
    if value <= 0:
        return 0.0
    return _clamp(100.0 * (math.log10(value) - math.log10(lo_usd))
                  / (math.log10(hi_usd) - math.log10(lo_usd)))


# -- sub-scores -----------------------------------------------------------

def score_liquidity(d):
    """50% reserve (log $100->$1M) + 30% 24h volume (log) + 20% liq/FDV."""
    reserve = _f(d.get("liquidity_usd"))
    volume = _f(d.get("volume_h24_usd"))
    fdv = _f(d.get("fdv_usd"))
    reserve_s = _log_scale(reserve)
    volume_s = _log_scale(volume)
    ratio = (reserve / fdv) if fdv > 0 else 0.0
    ratio_s = _clamp(ratio * 1000.0)  # ratio 0.10 -> 100, 0.01 -> 10
    return round(0.5 * reserve_s + 0.3 * volume_s + 0.2 * ratio_s, 1)


def score_momentum(d, category_median_h24=None):
    """Price change (vs category median when known) + buy/sell balance.

    Base 50, +/- 0.25 points per % of (relative) 24h change, clamped to
    [-80%, +200%]; buy share above/below 50% shifts up to +/-10 points;
    a positive 6h change adds up to +5.
    """
    h24 = _f(d.get("price_change_h24"))
    h6 = _f(d.get("price_change_h6"))
    if category_median_h24 is not None:
        h24 = h24 - category_median_h24
    base = 50.0 + _clamp(h24, -80.0, 200.0) * 0.25
    buys = _f(d.get("buys_h24"))
    sells = _f(d.get("sells_h24"))
    if buys + sells > 0:
        buy_share = buys / (buys + sells)
        base += _clamp((buy_share - 0.5) * 100.0, -10.0, 10.0)
    if h6 > 0:
        base += min(5.0, h6 * 0.1)
    return round(_clamp(base), 1)


def score_holder(d):
    """Holder count (log) + top-10 share. Returns None when no holder data.

    Keyless reality: GeckoTerminal has no holder endpoint and the public
    Solana RPC rate-limits getTokenLargestAccounts persistently, so this
    returns None unless an Analyst key supplied top-holder data.
    """
    count = d.get("holder_count")
    top10 = d.get("top10_share_pct")
    if count is None and top10 is None:
        return None
    parts = []
    if count is not None:
        parts.append(_log_scale(_f(count), lo_usd=10, hi_usd=100_000))
    if top10 is not None:
        # top-10 0% -> 100, 50% -> 50, 100% -> 0
        parts.append(_clamp(100.0 - _f(top10)))
    if not parts:
        return None
    return round(sum(parts) / len(parts), 1)


def score_security(d):
    """Mint authority revoked 40 + freeze revoked 30 + pool age>=1h 10
    + locked liquidity 20 (>=50% full, 1-50% half, 0/unknown none).
    If RPC could not read the mint, authorities are 'unverified' and the
    score is capped at 30 — never assumed safe."""
    score = 0.0
    mint_auth = d.get("mint_authority")  # None = revoked, str = live, "?" = unverified
    freeze_auth = d.get("freeze_authority")
    if mint_auth is None:
        score += 40.0
    elif mint_auth == "?":
        pass  # unverified: no points, capped below
    if freeze_auth is None:
        score += 30.0
    elif freeze_auth == "?":
        pass
    age_h = d.get("pool_age_hours")
    if age_h is not None and age_h >= MIN_POOL_AGE_HOURS_FOR_NO_LOCK:
        score += 10.0
    locked = d.get("locked_liquidity_pct")
    if locked is not None:
        locked = _f(locked)
        if locked >= 50:
            score += 20.0
        elif locked > 0:
            score += 10.0
    if mint_auth == "?" or freeze_auth == "?":
        score = min(score, 30.0)
    return round(score, 1)


def score_novelty(d):
    """Pool age: <24h scores 100, then -2 points per extra hour, floor 0.
    Tokens already indexed by CoinGecko lose 10 (less 'new')."""
    age_h = d.get("pool_age_hours")
    if age_h is None:
        return 50.0  # unknown age: neutral, not rewarded
    score = 100.0 if age_h < 24 else max(0.0, 100.0 - (age_h - 24) * 2.0)
    if d.get("coingecko_coin_id"):
        score -= 10.0
    return round(_clamp(score), 1)


# -- vetoes ----------------------------------------------------------------

def check_vetoes(d):
    """Return a list of red-flag veto reasons (empty = not vetoed)."""
    reasons = []
    liquidity = _f(d.get("liquidity_usd"))
    mint_auth = d.get("mint_authority")
    if mint_auth not in (None, "?") and liquidity < MIN_LIQUIDITY_FOR_LIVE_MINT_USD:
        reasons.append(
            f"Live mint authority ({mint_auth}) with liquidity "
            f"${liquidity:,.0f} < ${MIN_LIQUIDITY_FOR_LIVE_MINT_USD:,}"
        )
    top10 = d.get("top10_share_pct")
    if top10 is not None and _f(top10) > MAX_TOP10_SHARE_PCT:
        reasons.append(f"Top-10 holders own {_f(top10):.1f}% (> {MAX_TOP10_SHARE_PCT:.0f}%)")
    if d.get("honeypot") is True or d.get("cannot_sell") is True:
        reasons.append("Honeypot / cannot-sell flag raised")
    age_h = d.get("pool_age_hours")
    locked = d.get("locked_liquidity_pct")
    lock_signal = locked is not None and _f(locked) > 0
    if age_h is not None and age_h < MIN_POOL_AGE_HOURS_FOR_NO_LOCK and not lock_signal:
        reasons.append(
            f"Pool only {age_h * 60:.0f} min old with no liquidity-lock signal"
        )
    return reasons


def check_warnings(d):
    """Non-veto concerns worth flagging in the memo."""
    warnings = []
    mint_auth = d.get("mint_authority")
    freeze_auth = d.get("freeze_authority")
    if mint_auth not in (None, "?"):
        warnings.append("Mint authority still live — supply can be increased")
    if freeze_auth not in (None, "?"):
        warnings.append("Freeze authority still live — accounts can be frozen")
    if mint_auth == "?" or freeze_auth == "?":
        warnings.append("Mint/freeze authority UNVERIFIED (Solana RPC did not return the mint account)")
    locked = d.get("locked_liquidity_pct")
    if locked is None:
        warnings.append("Locked-liquidity percentage not reported by GeckoTerminal")
    elif _f(locked) == 0:
        warnings.append("No locked liquidity reported")
    if d.get("holder_count") is None and d.get("top10_share_pct") is None:
        warnings.append("Holder data unavailable keyless — Holder health not scored")
    if not d.get("coingecko_coin_id"):
        warnings.append("Not indexed by CoinGecko yet (no coin page)")
    return warnings


# -- top-level -------------------------------------------------------------

def score_token(d, category_median_h24=None):
    """Score one enriched token dict; returns a ScoreResult."""
    holder = score_holder(d)
    holder_available = holder is not None
    subscores = {
        "liquidity": score_liquidity(d),
        "momentum": score_momentum(d, category_median_h24),
        "holder": holder,
        "security": score_security(d),
        "novelty": score_novelty(d),
    }
    if holder_available:
        weights_used = dict(WEIGHTS)
    else:
        # Redistribute the 20 holder points proportionally: each weight / 0.80.
        weights_used = {k: round(v / 0.80, 2) for k, v in WEIGHTS.items() if k != "holder"}
    total = sum(subscores[k] * weights_used[k] / 100.0
                for k in weights_used if subscores.get(k) is not None)
    total = round(total, 1)

    vetoes = check_vetoes(d)
    warnings = check_warnings(d)
    if vetoes:
        verdict = "REJECTED"
    elif total >= 70:
        verdict = "WATCH"
    elif total >= 50:
        verdict = "NEUTRAL"
    elif total >= 30:
        verdict = "WEAK"
    else:
        verdict = "AVOID"
    return ScoreResult(
        mint=d.get("mint", ""),
        symbol=d.get("symbol", "?"),
        name=d.get("name", "?"),
        subscores=subscores,
        weights_used=weights_used,
        total=total,
        holder_available=holder_available,
        vetoes=vetoes,
        warnings=warnings,
        verdict=verdict,
    )
