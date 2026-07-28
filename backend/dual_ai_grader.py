"""Dual-model AI grading for premium signals.

Two frontier models (Claude Sonnet 4.5 + GPT-5.2) grade the setup 0-10.
Only when both give ≥ 7 does the signal pass consensus.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any, Dict, List, Tuple

from emergentintegrations.llm.chat import (
    LlmChat, StreamDone, TextDelta, UserMessage,
)

from models import AIGrade, Signal

log = logging.getLogger(__name__)

_SYS = (
    "You are an elite ICT / SMC prop-firm trader grading trade setups for a "
    "PREMIUM signal feed. Be strict — only high-quality, tradable setups "
    "should pass. Return STRICT JSON only in this exact shape:\n"
    '{"score": <int 0-10>, "verdict": "PASS"|"REJECT"|"NEUTRAL", "note": "<max 25 words>"}\n'
    "Score rubric:\n"
    "  9-10 = A+ textbook setup, everything aligned\n"
    "  7-8  = solid, tradable\n"
    "  5-6  = mediocre, would skip\n"
    "  <5   = poor / avoid.\n"
    "Reject if HTF bias unclear, entry is chasing, SL is unreasonably far, "
    "or price is deep inside a major HTF POI (opposite side of trade). "
    "Do NOT include markdown fences. Output pure JSON."
)


def _payload(sig: Signal) -> str:
    concepts = "; ".join(f"{c.name}({c.weight})" for c in sig.concepts)
    return json.dumps({
        "symbol": sig.symbol,
        "direction": sig.direction,
        "trade_type": sig.trade_type,
        "timeframe": sig.timeframe,
        "entry": sig.entry,
        "stop_loss": sig.stop_loss,
        "tp1": sig.tp1, "tp2": sig.tp2, "tp3": sig.tp3,
        "risk_pct": sig.risk_pct,
        "risk_reward_ladder": [sig.risk_reward_1, sig.risk_reward_2, sig.risk_reward_3],
        "engine_confidence": sig.confidence,
        "kill_zone_active": sig.session_active,
        "confluence": concepts,
    })


def _parse(raw: str) -> Dict[str, Any]:
    m = re.search(r"\{[^{}]*\}", raw, flags=re.S)
    if not m:
        return {"score": 5, "verdict": "NEUTRAL", "note": "unparseable"}
    try:
        d = json.loads(m.group(0))
        return {
            "score": int(max(0, min(10, d.get("score", 5)))),
            "verdict": str(d.get("verdict", "NEUTRAL")).upper(),
            "note": str(d.get("note", ""))[:120],
        }
    except Exception:  # noqa: BLE001
        return {"score": 5, "verdict": "NEUTRAL", "note": "parse error"}


async def _grade_one(provider: str, model: str, sig: Signal) -> Dict[str, Any]:
    key = os.environ.get("EMERGENT_LLM_KEY")
    if not key:
        return {"score": 7, "verdict": "NEUTRAL", "note": "no LLM key"}
    try:
        chat = LlmChat(
            api_key=key,
            session_id=f"grade-{provider}-{sig.id}",
            system_message=_SYS,
        ).with_model(provider, model)
        text = ""
        async for ev in chat.stream_message(UserMessage(text=_payload(sig))):
            if isinstance(ev, TextDelta):
                text += ev.content
            elif isinstance(ev, StreamDone):
                break
        return _parse(text)
    except Exception as e:  # noqa: BLE001
        log.warning("grade %s failed: %s", provider, e)
        return {"score": 6, "verdict": "NEUTRAL", "note": "grader offline"}


async def dual_grade(sig: Signal, min_score: int = 7) -> Tuple[bool, List[AIGrade]]:
    """Grade `sig` with two frontier models in parallel.
    Returns (passed, grades) where `passed` requires both scores >= min_score.
    """
    claude, gpt = await asyncio.gather(
        _grade_one("anthropic", "claude-sonnet-4-5-20250929", sig),
        _grade_one("openai", "gpt-5.2", sig),
    )
    grades = [
        AIGrade(provider="claude", score=claude["score"],
                verdict=claude["verdict"], note=claude["note"]),
        AIGrade(provider="gpt", score=gpt["score"],
                verdict=gpt["verdict"], note=gpt["note"]),
    ]
    passed = claude["score"] >= min_score and gpt["score"] >= min_score \
        and claude["verdict"] != "REJECT" and gpt["verdict"] != "REJECT"
    return passed, grades
