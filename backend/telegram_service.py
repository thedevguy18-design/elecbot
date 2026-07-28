"""Telegram bot integration.

Two responsibilities:
  * poll `getUpdates` so any user who says /start to the bot gets auto-added
    as a subscriber (chat_id captured automatically — no manual lookup needed)
  * broadcast formatted signal / exit messages to every enabled subscriber
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

log = logging.getLogger(__name__)


def _token() -> Optional[str]:
    return os.environ.get("TELEGRAM_BOT_TOKEN")


def _base() -> Optional[str]:
    t = _token()
    return f"https://api.telegram.org/bot{t}" if t else None


_offset = 0
_bot_info: Optional[Dict[str, Any]] = None
_lock = asyncio.Lock()


def is_configured() -> bool:
    return bool(_token())


async def get_bot_info() -> Optional[Dict[str, Any]]:
    """Cached call to /getMe so we can expose the bot's @username in the UI."""
    global _bot_info
    if _bot_info is not None:
        return _bot_info
    base = _base()
    if not base:
        return None
    async with httpx.AsyncClient(timeout=10) as cli:
        try:
            r = await cli.get(f"{base}/getMe")
            r.raise_for_status()
            _bot_info = r.json().get("result")
            return _bot_info
        except Exception as e:  # noqa: BLE001
            log.warning("telegram getMe failed: %s", e)
            return None


async def send(chat_id: str, text: str) -> bool:
    base = _base()
    if not base:
        return False
    async with httpx.AsyncClient(timeout=15) as cli:
        try:
            r = await cli.post(f"{base}/sendMessage", json={
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            })
            if r.status_code != 200:
                log.warning("telegram send %s failed %s: %s", chat_id, r.status_code, r.text[:200])
                return False
            return True
        except Exception as e:  # noqa: BLE001
            log.warning("telegram send exception: %s", e)
            return False


async def poll_updates(db) -> List[Dict[str, Any]]:
    """One shot poll of /getUpdates. Returns newly-added subscribers."""
    global _offset
    base = _base()
    if not base:
        return []
    async with _lock:
        subs_col = db["telegram_subscribers"]
        new_subs: List[Dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=15) as cli:
            try:
                r = await cli.get(f"{base}/getUpdates",
                                  params={"offset": _offset, "timeout": 0, "limit": 50})
                r.raise_for_status()
                updates = r.json().get("result", [])
            except Exception as e:  # noqa: BLE001
                log.warning("telegram getUpdates failed: %s", e)
                return []

            for u in updates:
                _offset = u["update_id"] + 1
                msg = u.get("message") or u.get("channel_post") or {}
                chat = msg.get("chat") or {}
                if not chat.get("id"):
                    continue
                chat_id = str(chat["id"])
                first_name = chat.get("first_name") or chat.get("title") or ""
                username = chat.get("username")
                text = (msg.get("text") or "").strip().lower()

                existing = await subs_col.find_one({"chat_id": chat_id})
                if not existing:
                    doc = {
                        "chat_id": chat_id,
                        "first_name": first_name,
                        "username": username,
                        "chat_type": chat.get("type"),
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "enabled": True,
                    }
                    await subs_col.insert_one(doc)
                    new_subs.append(doc)
                    await send(
                        chat_id,
                        "✅ <b>Connected to ICT Signals</b>\n\n"
                        "You'll receive every setup the engine fires — with entry, "
                        "SL, TP ladder, expected duration and suggested leverage.\n\n"
                        "Commands:\n"
                        "/stop  — pause alerts\n"
                        "/start — resume alerts",
                    )
                else:
                    if text in ("/start", "/enable", "/resume"):
                        await subs_col.update_one({"chat_id": chat_id}, {"$set": {"enabled": True}})
                        await send(chat_id, "🔔 Alerts <b>resumed</b>.")
                    elif text in ("/stop", "/pause", "/disable"):
                        await subs_col.update_one({"chat_id": chat_id}, {"$set": {"enabled": False}})
                        await send(chat_id, "🔕 Alerts <b>paused</b>. Send /start to resume.")

        return new_subs


async def broadcast(db, text: str) -> int:
    """Send `text` to every enabled subscriber. Returns count delivered."""
    if not _base():
        return 0
    subs = await db["telegram_subscribers"].find(
        {"enabled": True}, {"chat_id": 1, "_id": 0}
    ).to_list(1000)
    n = 0
    for s in subs:
        ok = await send(s["chat_id"], text)
        if ok:
            n += 1
    return n


# ---- formatting helpers ---------------------------------------------------

def _fmt_price(v: float) -> str:
    abs_v = abs(v)
    d = 2 if abs_v >= 1000 else 3 if abs_v >= 1 else 5 if abs_v >= 0.01 else 7
    return f"{v:,.{d}f}"


def format_signal_msg(sig) -> str:
    dir_icon = "🟢 LONG" if sig.direction == "LONG" else "🔴 SHORT"
    strat_badge = "💎 PREMIUM" if sig.strategy == "PREMIUM" else "⚡ ICT"
    lines = [
        f"{dir_icon}   <b>{sig.symbol}</b>   {strat_badge}",
        f"<i>{sig.trade_type} · {sig.timeframe.upper()} · Confidence {sig.confidence}%</i>",
        "",
        f"<b>Entry:</b>  <code>{_fmt_price(sig.entry)}</code>",
        f"<b>Stop:</b>   <code>{_fmt_price(sig.stop_loss)}</code>   ({sig.risk_pct:.2f}% risk)",
        f"<b>TP1:</b>    <code>{_fmt_price(sig.tp1)}</code>   ({sig.risk_reward_1}R)",
        f"<b>TP2:</b>    <code>{_fmt_price(sig.tp2)}</code>   ({sig.risk_reward_2}R)",
        f"<b>TP3:</b>    <code>{_fmt_price(sig.tp3)}</code>   ({sig.risk_reward_3}R)",
        "",
        f"⏱  <b>Expected duration:</b> {sig.expected_duration}",
        f"📊  <b>Analyzed on:</b> {sig.timeframe.upper()} (with 4H bias)",
        f"⚙️  <b>Suggested leverage:</b> {sig.suggested_leverage}x  (isolated, futures)",
        f"💰  <b>Size:</b> {sig.position_size_pct}% of account risk",
    ]
    if sig.ai_grades:
        grades = "  ·  ".join(f"{g.provider.upper()} {g.score}/10" for g in sig.ai_grades)
        lines += ["", f"🧠  <b>AI Consensus:</b> {grades}"]
    if sig.ai_reasoning:
        clip = sig.ai_reasoning[:500] + ("…" if len(sig.ai_reasoning) > 500 else "")
        lines += ["", clip]
    if sig.kill_zone and sig.session_active:
        lines += ["", f"🌐 Kill zone active: <b>{sig.kill_zone}</b>"]
    return "\n".join(lines)


def format_exit_msg(sig, status: str, exit_price: float) -> str:
    header = {
        "TP1_HIT": "🎯 <b>TP1 HIT</b>",
        "TP2_HIT": "🎯 <b>TP2 HIT</b>",
        "TP3_HIT": "🏆 <b>TP3 HIT — Full target</b>",
        "SL_HIT":  "🛑 <b>Stop loss hit</b>",
        "EXPIRED": "⏳ <b>Signal expired</b>",
    }.get(status, status)
    return (
        f"{header}\n\n"
        f"<b>{sig.symbol}</b> {sig.direction}   ({sig.strategy})\n"
        f"Entry: <code>{_fmt_price(sig.entry)}</code>\n"
        f"Exit:  <code>{_fmt_price(exit_price)}</code>\n"
        f"Duration: {sig.expected_duration}"
    )


def format_warning_msg(sig, current_price: float, distance_pct: float) -> str:
    return (
        f"⚠️  <b>{sig.symbol}</b> approaching stop\n\n"
        f"Direction: {sig.direction}   ({sig.strategy})\n"
        f"Current:   <code>{_fmt_price(current_price)}</code>\n"
        f"Stop:      <code>{_fmt_price(sig.stop_loss)}</code>   ({distance_pct:.2f}% away)\n\n"
        "Consider tightening SL to BE, closing partial, or exiting if the "
        "market structure has already flipped against you."
    )
