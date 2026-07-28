"""ICT (Inner Circle Trader) signal detection engine.

Concepts implemented:
  * Market Structure (BOS / CHoCH via swing highs/lows)
  * Liquidity Sweep (equal highs/lows taken by a wick)
  * Fair Value Gap (3-candle imbalance)
  * Order Block (last opposite candle before the impulse that created a FVG / BOS)
  * Optimal Trade Entry (61.8% - 79% retracement of the impulse leg)
  * Kill Zones (London 07-10 UTC, NY 12-16 UTC, Asia 00-04 UTC)

The engine consumes klines from Binance and returns a `Signal` object when
enough confluence is present. Tight stop-losses are always used - the SL sits
just beyond the swept liquidity / order block wick.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple, Dict
import logging

from models import ICTConcept, Signal, TradeDirection, TradeType

log = logging.getLogger(__name__)


# --- helpers ---------------------------------------------------------------

def _swings(candles: List[List[float]], lookback: int = 3) -> Tuple[List[int], List[int]]:
    """Return indices of swing highs and swing lows.

    A swing high is a candle whose high is greater than the highs of the
    `lookback` candles before AND after it.  Ditto for lows (inverted).
    """
    highs, lows = [], []
    n = len(candles)
    for i in range(lookback, n - lookback):
        h = candles[i][2]
        l = candles[i][3]
        if all(h > candles[i - k][2] for k in range(1, lookback + 1)) and \
           all(h > candles[i + k][2] for k in range(1, lookback + 1)):
            highs.append(i)
        if all(l < candles[i - k][3] for k in range(1, lookback + 1)) and \
           all(l < candles[i + k][3] for k in range(1, lookback + 1)):
            lows.append(i)
    return highs, lows


def _find_fvg(candles: List[List[float]], direction: TradeDirection) -> Optional[Dict]:
    """Look for the most recent Fair Value Gap in the last ~25 candles.

    Bullish FVG: candle[i-1].high < candle[i+1].low  (gap between them)
    Bearish FVG: candle[i-1].low  > candle[i+1].high
    Returns dict with top/bottom of gap and index.
    """
    n = len(candles)
    start = max(2, n - 25)
    for i in range(n - 2, start, -1):
        prev_h = candles[i - 1][2]; prev_l = candles[i - 1][3]
        next_h = candles[i + 1][2]; next_l = candles[i + 1][3]
        if direction == "LONG" and prev_h < next_l:
            return {"top": next_l, "bottom": prev_h, "index": i}
        if direction == "SHORT" and prev_l > next_h:
            return {"top": prev_l, "bottom": next_h, "index": i}
    return None


def _find_order_block(candles: List[List[float]], direction: TradeDirection, impulse_idx: int) -> Optional[Dict]:
    """The last opposite-colored candle before the impulse (index)."""
    for i in range(impulse_idx - 1, max(0, impulse_idx - 12), -1):
        o = candles[i][1]; c = candles[i][4]
        if direction == "LONG" and c < o:      # last bearish before bull impulse
            return {"top": max(o, c), "bottom": min(candles[i][3], candles[i][4]), "index": i}
        if direction == "SHORT" and c > o:     # last bullish before bear impulse
            return {"top": max(candles[i][2], candles[i][4]), "bottom": min(o, c), "index": i}
    return None


def _liquidity_sweep(candles: List[List[float]], highs: List[int], lows: List[int],
                     direction: TradeDirection) -> Optional[Dict]:
    """Check the last ~5 candles for a wick that took out the most recent swing.

    Sweep of highs => bearish setup (SHORT).
    Sweep of lows  => bullish setup (LONG).
    """
    n = len(candles)
    if direction == "SHORT" and highs:
        last_swing = highs[-1]
        swing_h = candles[last_swing][2]
        for i in range(n - 5, n):
            if candles[i][2] > swing_h and candles[i][4] < swing_h:
                return {"level": swing_h, "index": i}
    if direction == "LONG" and lows:
        last_swing = lows[-1]
        swing_l = candles[last_swing][3]
        for i in range(n - 5, n):
            if candles[i][3] < swing_l and candles[i][4] > swing_l:
                return {"level": swing_l, "index": i}
    return None


def _market_structure_shift(candles: List[List[float]], highs: List[int], lows: List[int]) -> Optional[str]:
    """Return 'BULL' if last close broke last swing high, 'BEAR' if broke last swing low."""
    if not candles:
        return None
    last_close = candles[-1][4]
    if highs and last_close > candles[highs[-1]][2]:
        return "BULL"
    if lows and last_close < candles[lows[-1]][3]:
        return "BEAR"
    return None


def _kill_zone(now: datetime) -> Tuple[Optional[str], bool]:
    """Return (session_name, active_flag) for the current UTC hour."""
    h = now.astimezone(timezone.utc).hour
    if 0 <= h < 4:
        return ("Asian", True)
    if 7 <= h < 10:
        return ("London", True)
    if 12 <= h < 16:
        return ("New York", True)
    # nearest upcoming
    if 4 <= h < 7:
        return ("London", False)
    if 10 <= h < 12:
        return ("New York", False)
    return ("Asian", False)


def _classify_trade_type(timeframe: str) -> TradeType:
    return {"1m": "Scalp", "5m": "Scalp", "15m": "Scalp",
            "30m": "Intraday", "1h": "Intraday", "4h": "Intraday",
            "1d": "Swing"}.get(timeframe, "Intraday")


# --- main engine ------------------------------------------------------------

def analyze(symbol: str, timeframe: str, candles: List[List[float]],
            higher_tf_bias: Optional[str] = None) -> Optional[Signal]:
    """Try to detect an ICT setup on the given candles.

    Returns a `Signal` if confluence >= threshold, else None.
    """
    if len(candles) < 60:
        return None

    highs, lows = _swings(candles, lookback=3)
    if len(highs) < 2 or len(lows) < 2:
        return None

    mss = _market_structure_shift(candles, highs, lows)
    if not mss:
        return None

    direction: TradeDirection = "LONG" if mss == "BULL" else "SHORT"

    # Higher timeframe bias filter (skip if strongly against us)
    if higher_tf_bias and higher_tf_bias != mss:
        # allow but penalise
        htf_aligned = False
    else:
        htf_aligned = True

    sweep = _liquidity_sweep(candles, highs, lows, direction)
    fvg = _find_fvg(candles, direction)
    ob_impulse_idx = fvg["index"] if fvg else len(candles) - 3
    ob = _find_order_block(candles, direction, ob_impulse_idx)

    if not fvg and not ob:
        return None

    # --- Confluence scoring -------------------------------------------------
    concepts: List[ICTConcept] = []
    score = 0

    concepts.append(ICTConcept(name="MSS", label="Market Structure Shift",
                               detail=f"{'Bullish' if direction=='LONG' else 'Bearish'} BOS/CHoCH confirmed",
                               weight=20))
    score += 20

    if sweep:
        concepts.append(ICTConcept(name="LiqSweep",
                                   label="Liquidity Sweep",
                                   detail=f"Prior {'high' if direction=='SHORT' else 'low'} @ {sweep['level']:.4f} taken",
                                   weight=20))
        score += 20

    if fvg:
        concepts.append(ICTConcept(name="FVG",
                                   label="Fair Value Gap",
                                   detail=f"Imbalance {fvg['bottom']:.4f} – {fvg['top']:.4f}",
                                   weight=15))
        score += 15

    if ob:
        concepts.append(ICTConcept(name="OB",
                                   label="Order Block",
                                   detail=f"{'Bullish' if direction=='LONG' else 'Bearish'} OB {ob['bottom']:.4f} – {ob['top']:.4f}",
                                   weight=15))
        score += 15

    # --- Build trade levels --------------------------------------------------
    price = candles[-1][4]

    # Entry: prefer FVG midpoint, fall back to OB top
    if fvg:
        entry = (fvg["top"] + fvg["bottom"]) / 2
    else:
        entry = ob["top"] if direction == "LONG" else ob["bottom"]

    # Stop loss: just beyond swept liquidity or OB extreme (tight)
    if sweep:
        sl_base = sweep["level"]
    elif ob:
        sl_base = ob["bottom"] if direction == "LONG" else ob["top"]
    else:
        sl_base = candles[-1][3] if direction == "LONG" else candles[-1][2]

    buffer = entry * 0.0015  # 0.15% padding
    if direction == "LONG":
        stop_loss = sl_base - buffer
        risk = entry - stop_loss
    else:
        stop_loss = sl_base + buffer
        risk = stop_loss - entry

    if risk <= 0 or risk / entry > 0.03:   # reject wide SL (> 3%)
        return None

    # OTE zone check (61.8-79% of last impulse)
    # Approx impulse = distance between last opposite swing and current price
    if direction == "LONG" and lows:
        impulse_low = candles[lows[-1]][3]
        impulse_high = max(c[2] for c in candles[lows[-1]:])
        ote_top = impulse_high - 0.62 * (impulse_high - impulse_low)
        ote_bot = impulse_high - 0.79 * (impulse_high - impulse_low)
        in_ote = ote_bot <= entry <= ote_top
    elif direction == "SHORT" and highs:
        impulse_high = candles[highs[-1]][2]
        impulse_low = min(c[3] for c in candles[highs[-1]:])
        ote_bot = impulse_low + 0.62 * (impulse_high - impulse_low)
        ote_top = impulse_low + 0.79 * (impulse_high - impulse_low)
        in_ote = ote_bot <= entry <= ote_top
    else:
        in_ote = False

    if in_ote:
        concepts.append(ICTConcept(name="OTE", label="Optimal Trade Entry",
                                   detail="Entry inside 62–79% Fibonacci retracement",
                                   weight=15))
        score += 15

    # Kill zone
    now = datetime.now(timezone.utc)
    zone, active = _kill_zone(now)
    if active:
        concepts.append(ICTConcept(name="KillZone", label=f"{zone} Kill Zone",
                                   detail="Trade taken inside high-liquidity session",
                                   weight=10))
        score += 10

    if htf_aligned:
        concepts.append(ICTConcept(name="HTF", label="HTF Bias Aligned",
                                   detail="Higher timeframe supports direction",
                                   weight=10))
        score += 10

    # Targets: 1:1.5 / 1:2.5 / 1:4 (tight SL + generous TPs)
    if direction == "LONG":
        tp1 = entry + risk * 1.5
        tp2 = entry + risk * 2.5
        tp3 = entry + risk * 4.0
    else:
        tp1 = entry - risk * 1.5
        tp2 = entry - risk * 2.5
        tp3 = entry - risk * 4.0

    # Confidence cap
    confidence = min(score, 98)
    if confidence < 55:
        return None

    trade_type = _classify_trade_type(timeframe)
    risk_pct = (risk / entry) * 100.0

    invalidation = (
        f"Signal invalidated on candle close beyond {stop_loss:.4f} "
        f"({'below' if direction=='LONG' else 'above'} the {'swept low' if sweep and direction=='LONG' else 'swept high' if sweep else 'order block'})."
    )

    return Signal(
        symbol=symbol,
        direction=direction,
        trade_type=trade_type,
        timeframe=timeframe,
        entry=round(entry, 6),
        stop_loss=round(stop_loss, 6),
        tp1=round(tp1, 6),
        tp2=round(tp2, 6),
        tp3=round(tp3, 6),
        risk_reward_1=1.5,
        risk_reward_2=2.5,
        risk_reward_3=4.0,
        risk_pct=round(risk_pct, 2),
        confidence=confidence,
        concepts=concepts,
        kill_zone=zone,
        session_active=active,
        invalidation=invalidation,
    )


def htf_bias(candles: List[List[float]]) -> Optional[str]:
    """Very simple higher-timeframe bias:
    if last close > EMA(20) of highs → BULL, else BEAR.
    """
    if len(candles) < 25:
        return None
    closes = [c[4] for c in candles[-25:]]
    ema = closes[0]
    k = 2 / (20 + 1)
    for c in closes[1:]:
        ema = c * k + ema * (1 - k)
    return "BULL" if closes[-1] > ema else "BEAR"
