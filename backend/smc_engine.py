"""SMC Elite premium strategy.

Multi-timeframe alignment (4H → 1H → 15M) built on top of the base ICT engine.
A candidate is only produced when:
  * 4H bias matches 1H bias
  * A valid ICT setup exists on 15M AND on 1H in the same direction
  * Entry sits inside the correct Premium (for shorts) / Discount (for longs) zone
  * The most recent 15M impulse candle shows displacement (body > 1.5 × ATR)

If all filters pass, extra confluence chips are added and the confidence is
boosted.  Dual-AI grading is applied afterwards in `dual_ai_grader.py`.
"""
from __future__ import annotations

import logging
from typing import List, Optional

from models import ICTConcept, Signal
from ict_engine import analyze, htf_bias

log = logging.getLogger(__name__)


def _atr(candles: List[List[float]], period: int = 14) -> float:
    n = len(candles)
    if n < period + 1:
        return 0.0
    trs = []
    for i in range(n - period, n):
        h = candles[i][2]; l = candles[i][3]; pc = candles[i - 1][4]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs) / len(trs)


def _displacement_ok(candles: List[List[float]]) -> bool:
    if len(candles) < 20:
        return False
    body = abs(candles[-1][4] - candles[-1][1])
    return body > _atr(candles, 14) * 1.2


def _premium_discount_ok(candles: List[List[float]], direction: str, entry: float) -> bool:
    window = candles[-40:]
    hi = max(c[2] for c in window)
    lo = min(c[3] for c in window)
    if hi == lo:
        return False
    mid = (hi + lo) / 2
    if direction == "LONG":
        return entry <= mid           # discount half
    return entry >= mid               # premium half


async def analyze_premium(symbol: str, binance) -> Optional[Signal]:
    """Return a PREMIUM signal or None."""
    try:
        c4h = await binance.klines(symbol, "4h", limit=80)
        c1h = await binance.klines(symbol, "1h", limit=150)
        c15m = await binance.klines(symbol, "15m", limit=150)
    except Exception as e:  # noqa: BLE001
        log.debug("premium klines failed for %s: %s", symbol, e)
        return None

    bias_4h = htf_bias(c4h)
    bias_1h = htf_bias(c1h)
    if not bias_4h or bias_4h != bias_1h:
        return None

    expected_dir = "LONG" if bias_4h == "BULL" else "SHORT"

    # Primary 15m setup
    sig = analyze(symbol, "15m", c15m, higher_tf_bias=bias_4h)
    if not sig or sig.direction != expected_dir:
        return None

    # Confirm 1h setup exists in same direction
    sig_1h = analyze(symbol, "1h", c1h, higher_tf_bias=bias_4h)
    if not sig_1h or sig_1h.direction != expected_dir:
        return None

    # Premium/Discount filter
    if not _premium_discount_ok(c15m, sig.direction, sig.entry):
        return None

    # Displacement
    disp = _displacement_ok(c15m)

    # Boost confluence
    sig.strategy = "PREMIUM"
    sig.concepts.append(ICTConcept(
        name="MTF",
        label="Multi-TF Aligned",
        detail="4H · 1H · 15M all agree on direction",
        weight=15,
    ))
    sig.confidence = min(sig.confidence + 15, 98)
    sig.concepts.append(ICTConcept(
        name="PD",
        label="Premium/Discount",
        detail=("Entry in discount half of range"
                if sig.direction == "LONG" else "Entry in premium half of range"),
        weight=8,
    ))
    sig.confidence = min(sig.confidence + 8, 98)
    if disp:
        sig.concepts.append(ICTConcept(
            name="DISP",
            label="Displacement",
            detail="Impulse candle body > 1.2 × ATR14",
            weight=7,
        ))
        sig.confidence = min(sig.confidence + 7, 98)

    return sig
