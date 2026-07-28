"""Small helpers for expected duration and suggested leverage."""
from __future__ import annotations


DURATION_HINTS = {
    "5m":  "30 min – 2 hrs",
    "15m": "1 – 4 hrs",
    "30m": "2 – 6 hrs",
    "1h":  "4 – 24 hrs",
    "4h":  "1 – 3 days",
    "1d":  "3 – 7 days",
}


def expected_duration(timeframe: str) -> str:
    return DURATION_HINTS.get(timeframe, "-")


def suggest_leverage(risk_pct: float, confidence: int, trade_type: str,
                     strategy: str = "ICT") -> int:
    """Pick a sensible isolated-margin leverage for futures.

    Formula: leverage that makes a 1% account risk when the SL distance is
    hit — then capped by trade type and boosted by confidence.  User asked
    for HIGH leverage — the cap is loose but never absurd.
    """
    risk_pct = max(risk_pct, 0.15)
    base = 1.0 / risk_pct                     # e.g. 0.5% risk => 2x leverage for 1% acct impact
    # scale up so a 1% SL still gives 10x-ish
    base *= 10
    cap = {"Scalp": 30, "Intraday": 20, "Swing": 10}.get(trade_type, 15)
    if strategy == "PREMIUM":
        cap += 10                             # premium setups allow more
    boost = 1.0 + max(0, confidence - 60) / 100.0   # 60->1.0, 90->1.3
    lev = round(min(base * boost, cap))
    return max(3, min(lev, 50))


def position_size_pct(confidence: int, strategy: str) -> float:
    """% of account to risk on the trade (SL distance = risked amount)."""
    if strategy == "PREMIUM":
        return 2.0 if confidence >= 80 else 1.5
    return 1.0 if confidence >= 70 else 0.75
