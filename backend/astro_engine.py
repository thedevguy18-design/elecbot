"""Cosmic + Alpha strategy — labelled experimental.

Combines:
  * Financial-astrology context (moon phase, Mercury retrograde, day numerology)
  * A Waqar-Zaka-style playbook I encode from publicly-known aspects of his
    approach: focus on mid-cap ETH / SOL ecosystem alts, longer 1h-4h holds,
    wider targets, narrative-driven picks.

Signals are still routed through the ICT engine — the cosmic layer just
biases confidence and picks the coin universe.  We explicitly do NOT claim
astrology has predictive value; the tab is for entertainment / vibes.
"""
from __future__ import annotations

import logging
import math
from datetime import date, datetime, timezone
from typing import List, Optional

from models import CosmicContext, ICTConcept, Signal
from ict_engine import analyze, htf_bias

log = logging.getLogger(__name__)

# Waqar-Zaka-inspired universe: ETH / SOL ecosystem + narrative picks
ALPHA_UNIVERSE: List[str] = [
    "ETHUSDT", "SOLUSDT", "INJUSDT", "ARBUSDT", "OPUSDT",
    "SUIUSDT", "TONUSDT", "APTUSDT", "NEARUSDT", "AVAXUSDT",
    "LINKUSDT", "ATOMUSDT",
]

ALPHA_TIMEFRAMES = ["1h", "4h"]   # longer holds

# 2026 Mercury retrograde windows (approx, source: astronomical almanacs)
_MERCURY_RX_2026 = [
    (date(2026, 2, 26), date(2026, 3, 20)),
    (date(2026, 6, 29), date(2026, 7, 23)),
    (date(2026, 10, 24), date(2026, 11, 13)),
]

# Known new-moon reference (2000-01-06 18:14 UT ≈ JD 2451550.26)
_LUNAR_CYCLE_DAYS = 29.53058867
_REFERENCE_NEW_MOON_JD = 2451550.26


def _julian_day(dt: datetime) -> float:
    dt = dt.astimezone(timezone.utc)
    y, m, d = dt.year, dt.month, dt.day
    if m <= 2:
        y -= 1; m += 12
    a = y // 100
    b = 2 - a + a // 4
    jd = int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5
    frac = (dt.hour + dt.minute / 60 + dt.second / 3600) / 24.0
    return jd + frac


def moon_phase(dt: Optional[datetime] = None) -> tuple[str, float]:
    """Return (phase_name, illumination_pct)."""
    dt = dt or datetime.now(timezone.utc)
    days_since = _julian_day(dt) - _REFERENCE_NEW_MOON_JD
    phase = (days_since % _LUNAR_CYCLE_DAYS) / _LUNAR_CYCLE_DAYS   # 0..1
    illum = (1 - math.cos(2 * math.pi * phase)) / 2 * 100.0
    labels = [
        (0.03, "New Moon"), (0.22, "Waxing Crescent"), (0.28, "First Quarter"),
        (0.47, "Waxing Gibbous"), (0.53, "Full Moon"), (0.72, "Waning Gibbous"),
        (0.78, "Last Quarter"), (0.97, "Waning Crescent"), (1.01, "New Moon"),
    ]
    name = "New Moon"
    for cap, label in labels:
        if phase <= cap:
            name = label
            break
    return name, round(illum, 1)


def mercury_retrograde(dt: Optional[datetime] = None) -> bool:
    dt = dt or datetime.now(timezone.utc)
    today = dt.date()
    for start, end in _MERCURY_RX_2026:
        if start <= today <= end:
            return True
    return False


def numerology_digit(dt: Optional[datetime] = None) -> int:
    dt = dt or datetime.now(timezone.utc)
    s = str(dt.day) + str(dt.month) + str(dt.year)
    total = sum(int(c) for c in s)
    while total > 9:
        total = sum(int(c) for c in str(total))
    return total


def cosmic_context(dt: Optional[datetime] = None) -> CosmicContext:
    dt = dt or datetime.now(timezone.utc)
    phase_name, illum = moon_phase(dt)
    rx = mercury_retrograde(dt)
    num = numerology_digit(dt)

    # Very rough bias heuristic (entertainment):
    #   * Waxing / Full moon lean bullish, Waning / New lean bearish
    #   * Mercury retrograde flips to caution / bearish
    #   * Lucky numbers 3/7/9 add bullish weight
    bias_score = 0
    if "Waxing" in phase_name or phase_name == "Full Moon":
        bias_score += 1
    if "Waning" in phase_name or phase_name == "New Moon":
        bias_score -= 1
    if rx:
        bias_score -= 2
    if num in (3, 7, 9):
        bias_score += 1
    if num in (4, 8):
        bias_score -= 1

    if bias_score >= 1:
        cosmic_bias = "BULLISH"
    elif bias_score <= -1:
        cosmic_bias = "BEARISH"
    else:
        cosmic_bias = "NEUTRAL"

    notes = [
        f"{phase_name} ({illum:.0f}% illuminated)",
        "Mercury retrograde — trim size, avoid revenge trades" if rx else "Mercury direct — clear execution window",
        f"Numerology day {num} — " + ("high-energy day" if num in (3, 7, 9) else "keep discipline"),
    ]

    return CosmicContext(
        moon_phase=phase_name,
        moon_illumination_pct=illum,
        mercury_retrograde=rx,
        day_of_month=dt.day,
        numerology_digit=num,
        cosmic_bias=cosmic_bias,
        notes=notes,
    )


async def analyze_astro(symbol: str, binance) -> Optional[Signal]:
    """Generate an ASTRO signal for a Waqar-Zaka-flavoured universe."""
    if symbol not in ALPHA_UNIVERSE:
        return None

    try:
        htf_candles = await binance.klines(symbol, "4h", limit=60)
        bias = htf_bias(htf_candles)
    except Exception as e:  # noqa: BLE001
        log.debug("astro htf %s failed: %s", symbol, e)
        return None

    best: Optional[Signal] = None
    for tf in ALPHA_TIMEFRAMES:
        try:
            kl = await binance.klines(symbol, tf, limit=200)
        except Exception:  # noqa: BLE001
            continue
        sig = analyze(symbol, tf, kl, higher_tf_bias=bias)
        if sig and (best is None or sig.confidence > best.confidence):
            best = sig
    if not best:
        return None

    ctx = cosmic_context()

    # Alignment with cosmic bias -> boost, misalignment -> penalise
    long_ok = ctx.cosmic_bias in ("BULLISH", "NEUTRAL")
    short_ok = ctx.cosmic_bias in ("BEARISH", "NEUTRAL")
    if best.direction == "LONG" and not long_ok:
        return None
    if best.direction == "SHORT" and not short_ok:
        return None

    boost = 8 if ctx.cosmic_bias != "NEUTRAL" else 4
    if ctx.mercury_retrograde:
        boost -= 5

    best.strategy = "ASTRO"
    best.confidence = max(50, min(best.confidence + boost, 96))
    best.concepts.append(ICTConcept(
        name="MOON",
        label=f"{ctx.moon_phase}",
        detail=f"Illumination {ctx.moon_illumination_pct}%",
        weight=5,
    ))
    if ctx.mercury_retrograde:
        best.concepts.append(ICTConcept(
            name="MRX",
            label="Mercury Retrograde",
            detail="Size trimmed, longer targets prioritised",
            weight=-5,
        ))
    best.concepts.append(ICTConcept(
        name="ZAKA",
        label="Alpha Playbook",
        detail="Mid-cap ecosystem alt · HTF hold · wider target",
        weight=6,
    ))
    best.concepts.append(ICTConcept(
        name="NUM",
        label=f"Numerology {ctx.numerology_digit}",
        detail="Higher-energy day" if ctx.numerology_digit in (3, 7, 9) else "Discipline day",
        weight=3,
    ))

    # Widen TP3 to reflect longer-hold style (Zaka-esque bigger targets)
    risk = abs(best.entry - best.stop_loss)
    if best.direction == "LONG":
        best.tp3 = round(best.entry + risk * 6.0, 6)
    else:
        best.tp3 = round(best.entry - risk * 6.0, 6)
    best.risk_reward_3 = 6.0

    return best
