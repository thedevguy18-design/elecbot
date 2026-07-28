"""Claude Sonnet 4.5 explainer for ICT signals via emergentintegrations.

We accumulate a streaming response and return the full text - no UI streaming
needed for a one-shot signal explanation.
"""
from __future__ import annotations

import os
import logging
from typing import List

from emergentintegrations.llm.chat import (
    LlmChat, UserMessage, TextDelta, StreamDone,
)

from models import Signal

log = logging.getLogger(__name__)

_SYS_MSG = (
    "You are an elite ICT (Inner Circle Trader) mentor turning a raw signal "
    "into a crisp, actionable trade brief. Speak like a professional prop-firm "
    "trader: confident, concise, no fluff, no financial-advice disclaimers. "
    "3-5 short sentences MAX. Explain: (1) the ICT logic behind the setup, "
    "(2) why entry sits where it sits, (3) what invalidates the idea. "
    "Never mention accuracy percentages. Do NOT use markdown headings."
)


def _prompt_for(sig: Signal) -> str:
    concepts = ", ".join(f"{c.label} ({c.detail})" for c in sig.concepts)
    return (
        f"Signal: {sig.symbol} {sig.direction} on {sig.timeframe} ({sig.trade_type}).\n"
        f"Entry: {sig.entry}  |  Stop Loss: {sig.stop_loss}  |  "
        f"TP1: {sig.tp1}  TP2: {sig.tp2}  TP3: {sig.tp3}  |  Risk: {sig.risk_pct}%\n"
        f"Kill Zone: {sig.kill_zone} (active: {sig.session_active}).\n"
        f"Detected ICT confluence: {concepts}.\n"
        f"Confidence score: {sig.confidence}/100.\n\n"
        "Write the brief now."
    )


async def explain(sig: Signal) -> str:
    """Return an AI-generated plain-English brief for a signal.

    Falls back to a deterministic sentence if the LLM call fails so the app
    never blocks on network flakes.
    """
    key = os.environ.get("EMERGENT_LLM_KEY")
    if not key:
        return _fallback(sig)

    try:
        chat = LlmChat(
            api_key=key,
            session_id=f"sig-{sig.id}",
            system_message=_SYS_MSG,
        ).with_model("anthropic", "claude-sonnet-4-5-20250929")

        buf: List[str] = []
        async for ev in chat.stream_message(UserMessage(text=_prompt_for(sig))):
            if isinstance(ev, TextDelta):
                buf.append(ev.content)
            elif isinstance(ev, StreamDone):
                break
        text = "".join(buf).strip()
        return text or _fallback(sig)
    except Exception as e:  # noqa: BLE001
        log.warning("AI reasoner failed for %s: %s", sig.symbol, e)
        return _fallback(sig)


def _fallback(sig: Signal) -> str:
    d = "long" if sig.direction == "LONG" else "short"
    return (
        f"{sig.symbol} is offering a {d} setup on the {sig.timeframe} chart. "
        f"Price has produced a market structure shift with confluence from "
        f"{', '.join(c.name for c in sig.concepts[:3])}. Entry sits at "
        f"{sig.entry} with a tight stop at {sig.stop_loss} "
        f"({sig.risk_pct}% risk); the idea invalidates on a close beyond that level."
    )
