"""Daily report generator + expert-take (second AI perspective)."""
from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from emergentintegrations.llm.chat import (
    LlmChat, StreamDone, TextDelta, UserMessage,
)

from models import Signal

log = logging.getLogger(__name__)

# PKT is UTC+5. Daily report at 22:30 PKT = 17:30 UTC.
DAILY_REPORT_UTC_HOUR = 17
DAILY_REPORT_UTC_MIN = 30


async def build_daily_summary(db) -> Dict[str, Any]:
    """Aggregate today's results (24h window ending now)."""
    now = datetime.now(timezone.utc)
    since_iso = (now - timedelta(hours=24)).isoformat()

    docs = await db["signals"].find(
        {"created_at": {"$gte": since_iso}}, {"_id": 0},
    ).to_list(500)

    total = len(docs)
    resolved = [d for d in docs if d.get("status") not in ("ACTIVE",)]
    wins = [d for d in resolved if d["status"] in ("TP1_HIT", "TP2_HIT", "TP3_HIT")]
    losses = [d for d in resolved if d["status"] == "SL_HIT"]
    active = [d for d in docs if d["status"] == "ACTIVE"]

    win_rate = round((len(wins) / len(resolved)) * 100.0, 1) if resolved else 0.0
    by_strategy: Dict[str, Dict[str, int]] = {}
    for d in docs:
        s = d.get("strategy") or "ICT"
        by_strategy.setdefault(s, {"total": 0, "wins": 0, "losses": 0, "active": 0})
        by_strategy[s]["total"] += 1
        if d["status"] in ("TP1_HIT", "TP2_HIT", "TP3_HIT"):
            by_strategy[s]["wins"] += 1
        elif d["status"] == "SL_HIT":
            by_strategy[s]["losses"] += 1
        elif d["status"] == "ACTIVE":
            by_strategy[s]["active"] += 1

    # best pair
    from collections import Counter
    best = None
    if wins:
        best = Counter(d["symbol"] for d in wins).most_common(1)[0][0]

    return {
        "generated_at": now.isoformat(),
        "total": total,
        "resolved": len(resolved),
        "wins": len(wins),
        "losses": len(losses),
        "active": len(active),
        "win_rate": win_rate,
        "by_strategy": by_strategy,
        "best_pair": best,
    }


def format_daily_report_msg(summary: Dict[str, Any]) -> str:
    lines = [
        "📊 <b>Daily Report</b>  ·  22:30 PKT",
        f"<i>{summary['generated_at'][:16].replace('T', ' ')} UTC</i>",
        "",
        f"Signals fired:   <b>{summary['total']}</b>",
        f"Resolved:        {summary['resolved']}  (✅ {summary['wins']}  ·  🛑 {summary['losses']})",
        f"Still active:    {summary['active']}",
        f"Win rate:        <b>{summary['win_rate']}%</b>",
    ]
    if summary.get("best_pair"):
        lines.append(f"Best performer:  <b>{summary['best_pair']}</b>")
    lines.append("")
    lines.append("<b>By strategy:</b>")
    for k, v in (summary.get("by_strategy") or {}).items():
        lines.append(f"  · {k}: {v['total']} total  |  {v['wins']}W {v['losses']}L  ·  {v['active']} active")
    lines.append("")
    lines.append("Sleep tight. Fresh scans continue overnight. 🌙")
    return "\n".join(lines)


# ---- Auto-BE nudge --------------------------------------------------------

def format_be_nudge(sig: Signal, tp: float) -> str:
    return (
        f"🎯 <b>TP1 hit — move stop to break-even</b>\n\n"
        f"<b>{sig.symbol}</b> {sig.direction}  ({sig.strategy})\n"
        f"Entry: <code>{sig.entry}</code>\n"
        f"TP1 filled at ~<code>{tp}</code>\n\n"
        "👉 Move SL to entry now, hold remaining size for TP2 / TP3.\n"
        "This locks in a risk-free runner and frees your margin."
    )


# ---- Expert take (second AI perspective) ----------------------------------

_EXPERT_SYS = (
    "You are a battle-tested discretionary crypto futures trader with 10+ "
    "years across bull and bear cycles.  Given a raw ICT-style signal, you "
    "give a *different* angle than the pure-algorithmic ICT brief — you "
    "talk about market context, sentiment, funding rates, correlation with "
    "BTC, common traps, and how a prop-firm risk manager would size it.  "
    "3-4 sentences MAX.  Never mention accuracy numbers.  No markdown."
)


def _payload(sig: Signal) -> str:
    concepts = ", ".join(c.label for c in sig.concepts)
    return (
        f"Setup: {sig.symbol} {sig.direction} on {sig.timeframe} ({sig.strategy}).\n"
        f"Entry {sig.entry}, SL {sig.stop_loss}, TP1 {sig.tp1}, TP2 {sig.tp2}, TP3 {sig.tp3}.\n"
        f"Risk {sig.risk_pct}%.  Suggested lev {sig.suggested_leverage}x.\n"
        f"ICT confluence: {concepts}.\n"
        "Give your discretionary trader's take."
    )


async def expert_take(sig: Signal) -> str:
    key = os.environ.get("EMERGENT_LLM_KEY")
    if not key:
        return ""
    try:
        chat = LlmChat(
            api_key=key,
            session_id=f"exp-{sig.id}",
            system_message=_EXPERT_SYS,
        ).with_model("openai", "gpt-5.2")
        buf: List[str] = []
        async for ev in chat.stream_message(UserMessage(text=_payload(sig))):
            if isinstance(ev, TextDelta):
                buf.append(ev.content)
            elif isinstance(ev, StreamDone):
                break
        return "".join(buf).strip()
    except Exception as e:  # noqa: BLE001
        log.warning("expert take failed: %s", e)
        return ""
