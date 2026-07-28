"""FastAPI server for the ICT Crypto Signals AI agent."""
from __future__ import annotations

import asyncio
import logging
import os
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from starlette.middleware.cors import CORSMiddleware

from models import CosmicContext, PriceTick, Signal, SignalStats, TelegramStatus
from binance_service import BinanceClient, DEFAULT_SYMBOLS
from ict_engine import analyze, htf_bias
from smc_engine import analyze_premium
from dual_ai_grader import dual_grade
from execution_hints import expected_duration, position_size_pct, suggest_leverage
from astro_engine import ALPHA_UNIVERSE, analyze_astro, cosmic_context
from reports import build_daily_summary, expert_take, format_be_nudge, format_daily_report_msg, DAILY_REPORT_UTC_HOUR, DAILY_REPORT_UTC_MIN
import ai_reasoner
import telegram_service as tg


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("ict-signals")


# --- Mongo ------------------------------------------------------------------

mongo_url = os.environ["MONGO_URL"]
mongo_client = AsyncIOMotorClient(mongo_url)
db = mongo_client[os.environ["DB_NAME"]]

signals_col = db["signals"]

# --- Binance ----------------------------------------------------------------

binance = BinanceClient()

# --- Scanner config ---------------------------------------------------------

SCAN_INTERVAL_SEC = 300              # 5 minutes – ICT
PREMIUM_INTERVAL_SEC = 900           # 15 minutes – SMC Elite (heavier, dual-AI grading)
ASTRO_INTERVAL_SEC = 1800            # 30 minutes – Cosmic + Alpha
TG_POLL_INTERVAL_SEC = 15            # subscribers auto-detect
EXIT_MONITOR_INTERVAL_SEC = 30       # live price monitor for warnings
DAILY_REPORT_CHECK_SEC = 60          # tick that fires at 17:30 UTC / 22:30 PKT
TIMEFRAMES = ["5m", "15m", "1h"]

_scan_lock = asyncio.Lock()
_premium_lock = asyncio.Lock()
_astro_lock = asyncio.Lock()
_warned_ids: set[str] = set()        # signals we've already sent an approach-warning for
_be_nudged_ids: set[str] = set()     # signals we've already sent a BE nudge for
_last_daily_report_date: Optional[str] = None


# --- Serialisation helpers --------------------------------------------------

def _sig_doc(sig: Signal) -> dict:
    d = sig.model_dump()
    d["created_at"] = d["created_at"].isoformat()
    if d.get("resolved_at"):
        d["resolved_at"] = d["resolved_at"].isoformat()
    # strip live-only fields before persisting
    for f in ("current_price", "distance_to_sl_pct", "distance_to_tp1_pct", "danger"):
        d.pop(f, None)
    return d


def _sig_from_doc(doc: dict) -> Signal:
    doc = {k: v for k, v in doc.items() if k != "_id"}
    if isinstance(doc.get("created_at"), str):
        doc["created_at"] = datetime.fromisoformat(doc["created_at"])
    if isinstance(doc.get("resolved_at"), str):
        doc["resolved_at"] = datetime.fromisoformat(doc["resolved_at"])
    return Signal(**doc)


async def _existing_active_symbols(strategy: Optional[str] = None) -> set:
    q: dict = {"status": "ACTIVE"}
    if strategy:
        q["strategy"] = strategy
    docs = await signals_col.find(q, {"symbol": 1, "_id": 0}).to_list(400)
    return {d["symbol"] for d in docs}


def _enrich(sig: Signal, price: Optional[float]) -> Signal:
    """Add live-price augment fields (not persisted)."""
    if price is None:
        return sig
    sig.current_price = price
    risk = abs(sig.entry - sig.stop_loss)
    if sig.direction == "LONG":
        dist_sl = price - sig.stop_loss
        dist_tp1 = sig.tp1 - price
    else:
        dist_sl = sig.stop_loss - price
        dist_tp1 = price - sig.tp1
    sig.distance_to_sl_pct = round((dist_sl / price) * 100.0, 3)
    sig.distance_to_tp1_pct = round((dist_tp1 / price) * 100.0, 3)
    sig.danger = risk > 0 and dist_sl < risk * 0.25
    return sig


async def _augment_signals(sigs: List[Signal]) -> List[Signal]:
    """Attach current price + danger flag to a list of signals."""
    active_syms = list({s.symbol for s in sigs if s.status == "ACTIVE"})
    price_map: dict = {}
    if active_syms:
        try:
            ticks = await binance.ticker_24h(active_syms)
            price_map = {t["symbol"]: float(t["lastPrice"]) for t in ticks}
        except Exception as e:  # noqa: BLE001
            log.debug("augment ticker failed: %s", e)
    return [_enrich(s, price_map.get(s.symbol)) for s in sigs]


# --- Resolve / exit monitor -------------------------------------------------

async def _resolve_active_signals() -> None:
    """Mark TP/SL hits AND broadcast Telegram warnings when close to SL."""
    docs = await signals_col.find({"status": "ACTIVE"}, {"_id": 0}).to_list(400)
    if not docs:
        return
    symbols = list({d["symbol"] for d in docs})
    try:
        ticks = await binance.ticker_24h(symbols)
    except Exception as e:  # noqa: BLE001
        log.warning("ticker_24h failed: %s", e)
        return
    price_map = {t["symbol"]: float(t["lastPrice"]) for t in ticks}

    now_iso = datetime.now(timezone.utc).isoformat()
    for d in docs:
        p = price_map.get(d["symbol"])
        if p is None:
            continue
        dirn = d["direction"]
        hit = None
        if (dirn == "LONG" and p <= d["stop_loss"]) or (dirn == "SHORT" and p >= d["stop_loss"]):
            hit = ("SL_HIT", d["stop_loss"], "Stop loss hit")
        elif (dirn == "LONG" and p >= d["tp3"]) or (dirn == "SHORT" and p <= d["tp3"]):
            hit = ("TP3_HIT", d["tp3"], "TP3 hit")
        elif (dirn == "LONG" and p >= d["tp2"]) or (dirn == "SHORT" and p <= d["tp2"]):
            hit = ("TP2_HIT", d["tp2"], "TP2 hit")
        elif (dirn == "LONG" and p >= d["tp1"]) or (dirn == "SHORT" and p <= d["tp1"]):
            hit = ("TP1_HIT", d["tp1"], "TP1 hit")

        if not hit:
            created = datetime.fromisoformat(d["created_at"])
            if datetime.now(timezone.utc) - created > timedelta(hours=24):
                hit = ("EXPIRED", p, "Signal expired after 24h")

        if hit:
            status, exit_price, reason = hit
            await signals_col.update_one(
                {"id": d["id"]},
                {"$set": {
                    "status": status,
                    "resolved_at": now_iso,
                    "exit_price": float(exit_price),
                    "exit_reason": reason,
                }},
            )
            log.info("Signal %s %s -> %s", d["symbol"], d["id"][:8], status)
            try:
                sig_obj = _sig_from_doc({**d, "status": status, "exit_price": float(exit_price)})
                await tg.broadcast(db, tg.format_exit_msg(sig_obj, status, float(exit_price)))
                # Auto-BE nudge on TP1 hit
                if status == "TP1_HIT" and d["id"] not in _be_nudged_ids:
                    _be_nudged_ids.add(d["id"])
                    await tg.broadcast(db, format_be_nudge(sig_obj, float(exit_price)))
            except Exception as e:  # noqa: BLE001
                log.debug("tg exit broadcast failed: %s", e)
        else:
            # Approach warning if within 25% of the SL distance from entry
            risk = abs(d["entry"] - d["stop_loss"])
            if risk <= 0:
                continue
            if dirn == "LONG":
                dist = p - d["stop_loss"]
            else:
                dist = d["stop_loss"] - p
            if 0 < dist < risk * 0.25 and d["id"] not in _warned_ids:
                _warned_ids.add(d["id"])
                try:
                    sig_obj = _sig_from_doc(d)
                    pct = abs(dist / p * 100.0)
                    await tg.broadcast(db, tg.format_warning_msg(sig_obj, p, pct))
                except Exception as e:  # noqa: BLE001
                    log.debug("tg warn broadcast failed: %s", e)


# --- ICT scanner ------------------------------------------------------------

async def _scan_once() -> List[Signal]:
    async with _scan_lock:
        active_symbols = await _existing_active_symbols(strategy="ICT")
        fresh: List[Signal] = []
        for symbol in DEFAULT_SYMBOLS:
            if symbol in active_symbols:
                continue
            try:
                htf_candles = await binance.klines(symbol, "4h", limit=60)
                bias = htf_bias(htf_candles)
                best: Optional[Signal] = None
                for tf in TIMEFRAMES:
                    try:
                        kl = await binance.klines(symbol, tf, limit=150)
                    except Exception as e:  # noqa: BLE001
                        log.debug("klines %s %s failed: %s", symbol, tf, e)
                        continue
                    sig = analyze(symbol, tf, kl, higher_tf_bias=bias)
                    if sig and (best is None or sig.confidence > best.confidence):
                        best = sig
                if best:
                    exists = await signals_col.find_one(
                        {"symbol": symbol, "status": "ACTIVE"}, {"_id": 1}
                    )
                    if exists:
                        active_symbols.add(symbol)
                        continue
                    best.strategy = "ICT"
                    best.expected_duration = expected_duration(best.timeframe)
                    best.suggested_leverage = suggest_leverage(
                        best.risk_pct, best.confidence, best.trade_type, "ICT"
                    )
                    best.position_size_pct = position_size_pct(best.confidence, "ICT")
                    try:
                        best.ai_reasoning = await ai_reasoner.explain(best)
                    except Exception as e:  # noqa: BLE001
                        log.warning("AI explain failed: %s", e)
                        best.ai_reasoning = ai_reasoner._fallback(best)
                    try:
                        best.expert_take = await expert_take(best)
                    except Exception:  # noqa: BLE001
                        best.expert_take = None
                    await signals_col.insert_one(_sig_doc(best))
                    fresh.append(best)
                    log.info("[ICT] %s %s %s conf=%d",
                             best.symbol, best.direction, best.timeframe, best.confidence)
                    active_symbols.add(symbol)
                    try:
                        await tg.broadcast(db, tg.format_signal_msg(best))
                    except Exception as e:  # noqa: BLE001
                        log.debug("tg broadcast failed: %s", e)
            except Exception as e:  # noqa: BLE001
                log.warning("scan %s failed: %s", symbol, e)
        return fresh


# --- Premium (SMC Elite + Dual-AI) scanner ----------------------------------

async def _scan_premium_once() -> List[Signal]:
    async with _premium_lock:
        active_syms = await _existing_active_symbols(strategy="PREMIUM")
        fresh: List[Signal] = []
        for symbol in DEFAULT_SYMBOLS:
            if symbol in active_syms:
                continue
            try:
                cand = await analyze_premium(symbol, binance)
                if not cand:
                    continue
                cand.strategy = "PREMIUM"
                # Dual-AI consensus
                passed, grades = await dual_grade(cand, min_score=7)
                cand.ai_grades = grades
                if not passed:
                    log.info("[PREMIUM] %s rejected by AI consensus %s",
                             symbol, [(g.provider, g.score) for g in grades])
                    continue
                exists = await signals_col.find_one(
                    {"symbol": symbol, "status": "ACTIVE", "strategy": "PREMIUM"},
                    {"_id": 1},
                )
                if exists:
                    continue
                cand.expected_duration = expected_duration(cand.timeframe)
                cand.suggested_leverage = suggest_leverage(
                    cand.risk_pct, cand.confidence, cand.trade_type, "PREMIUM"
                )
                cand.position_size_pct = position_size_pct(cand.confidence, "PREMIUM")
                try:
                    cand.ai_reasoning = await ai_reasoner.explain(cand)
                except Exception:  # noqa: BLE001
                    cand.ai_reasoning = ai_reasoner._fallback(cand)
                try:
                    cand.expert_take = await expert_take(cand)
                except Exception:  # noqa: BLE001
                    cand.expert_take = None
                await signals_col.insert_one(_sig_doc(cand))
                fresh.append(cand)
                log.info("[PREMIUM] ✅ %s %s %s conf=%d (AI %s)",
                         cand.symbol, cand.direction, cand.timeframe, cand.confidence,
                         [(g.provider, g.score) for g in grades])
                active_syms.add(symbol)
                try:
                    await tg.broadcast(db, tg.format_signal_msg(cand))
                except Exception as e:  # noqa: BLE001
                    log.debug("tg premium broadcast failed: %s", e)
            except Exception as e:  # noqa: BLE001
                log.warning("premium scan %s failed: %s", symbol, e)
        return fresh


# --- Astro (Cosmic + Alpha) scanner ----------------------------------------

async def _scan_astro_once() -> List[Signal]:
    async with _astro_lock:
        active_syms = await _existing_active_symbols(strategy="ASTRO")
        fresh: List[Signal] = []
        for symbol in ALPHA_UNIVERSE:
            if symbol in active_syms:
                continue
            try:
                cand = await analyze_astro(symbol, binance)
                if not cand:
                    continue
                exists = await signals_col.find_one(
                    {"symbol": symbol, "status": "ACTIVE", "strategy": "ASTRO"},
                    {"_id": 1},
                )
                if exists:
                    continue
                cand.expected_duration = expected_duration(cand.timeframe)
                cand.suggested_leverage = suggest_leverage(
                    cand.risk_pct, cand.confidence, cand.trade_type, "ASTRO"
                )
                cand.position_size_pct = position_size_pct(cand.confidence, "ASTRO")
                try:
                    cand.ai_reasoning = await ai_reasoner.explain(cand)
                except Exception:  # noqa: BLE001
                    cand.ai_reasoning = ai_reasoner._fallback(cand)
                try:
                    cand.expert_take = await expert_take(cand)
                except Exception:  # noqa: BLE001
                    cand.expert_take = None
                await signals_col.insert_one(_sig_doc(cand))
                fresh.append(cand)
                log.info("[ASTRO] %s %s %s conf=%d", cand.symbol, cand.direction, cand.timeframe, cand.confidence)
                active_syms.add(symbol)
                try:
                    await tg.broadcast(db, tg.format_signal_msg(cand))
                except Exception as e:  # noqa: BLE001
                    log.debug("tg astro broadcast failed: %s", e)
            except Exception as e:  # noqa: BLE001
                log.warning("astro scan %s failed: %s", symbol, e)
        return fresh


# --- Background loops -------------------------------------------------------

async def _seed_if_empty() -> None:
    if await signals_col.count_documents({}) == 0:
        log.info("No signals in DB - running initial scan…")
        try:
            fresh = await _scan_once()
            log.info("Seed scan produced %d signals", len(fresh))
        except Exception as e:  # noqa: BLE001
            log.warning("Initial scan failed: %s", e)


async def _ict_loop() -> None:
    while True:
        try:
            await _resolve_active_signals()
            fresh = await _scan_once()
            log.info("ICT scan complete – %d new", len(fresh))
        except Exception as e:  # noqa: BLE001
            log.exception("ICT loop crashed: %s", e)
        await asyncio.sleep(SCAN_INTERVAL_SEC)


async def _premium_loop() -> None:
    # small delay so ICT seed lands first
    await asyncio.sleep(30)
    while True:
        try:
            fresh = await _scan_premium_once()
            log.info("PREMIUM scan complete – %d new", len(fresh))
        except Exception as e:  # noqa: BLE001
            log.exception("PREMIUM loop crashed: %s", e)
        await asyncio.sleep(PREMIUM_INTERVAL_SEC)


async def _astro_loop() -> None:
    await asyncio.sleep(60)
    while True:
        try:
            fresh = await _scan_astro_once()
            log.info("ASTRO scan complete – %d new", len(fresh))
        except Exception as e:  # noqa: BLE001
            log.exception("ASTRO loop crashed: %s", e)
        await asyncio.sleep(ASTRO_INTERVAL_SEC)


async def _daily_report_loop() -> None:
    """Fires at 17:30 UTC == 22:30 PKT once per day, broadcasts summary."""
    global _last_daily_report_date
    while True:
        try:
            now = datetime.now(timezone.utc)
            date_str = now.date().isoformat()
            if (now.hour == DAILY_REPORT_UTC_HOUR
                    and now.minute >= DAILY_REPORT_UTC_MIN
                    and _last_daily_report_date != date_str):
                summary = await build_daily_summary(db)
                text = format_daily_report_msg(summary)
                sent = await tg.broadcast(db, text)
                _last_daily_report_date = date_str
                log.info("Daily report broadcast to %d subscribers", sent)
        except Exception as e:  # noqa: BLE001
            log.exception("daily report loop crashed: %s", e)
        await asyncio.sleep(DAILY_REPORT_CHECK_SEC)


async def _exit_monitor_loop() -> None:
    """Fast loop – purely for TP/SL/warning detection, no engine scans."""
    while True:
        try:
            await _resolve_active_signals()
        except Exception as e:  # noqa: BLE001
            log.exception("exit monitor crashed: %s", e)
        await asyncio.sleep(EXIT_MONITOR_INTERVAL_SEC)


async def _telegram_loop() -> None:
    while True:
        try:
            await tg.poll_updates(db)
        except Exception as e:  # noqa: BLE001
            log.debug("tg poll failed: %s", e)
        await asyncio.sleep(TG_POLL_INTERVAL_SEC)


# --- FastAPI lifespan -------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    async def _boot():
        await _seed_if_empty()

    tasks = [
        asyncio.create_task(_boot()),
        asyncio.create_task(_ict_loop()),
        asyncio.create_task(_premium_loop()),
        asyncio.create_task(_astro_loop()),
        asyncio.create_task(_exit_monitor_loop()),
        asyncio.create_task(_telegram_loop()),
        asyncio.create_task(_daily_report_loop()),
    ]
    log.info("Background loops started (ICT %ds · PREMIUM %ds · ASTRO %ds · EXIT %ds · TG %ds · DAILY %ds)",
             SCAN_INTERVAL_SEC, PREMIUM_INTERVAL_SEC, ASTRO_INTERVAL_SEC,
             EXIT_MONITOR_INTERVAL_SEC, TG_POLL_INTERVAL_SEC, DAILY_REPORT_CHECK_SEC)
    try:
        yield
    finally:
        for t in tasks:
            t.cancel()
            try:
                await t
            except asyncio.CancelledError:
                pass
        await binance.close()
        mongo_client.close()


app = FastAPI(title="ICT Crypto Signals AI", lifespan=lifespan)
api = APIRouter(prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Routes -----------------------------------------------------------------

@api.get("/")
async def root():
    return {"service": "ICT Crypto Signals AI", "status": "running"}


@api.get("/prices", response_model=List[PriceTick])
async def prices():
    data = await binance.ticker_24h(DEFAULT_SYMBOLS)
    return [
        PriceTick(
            symbol=t["symbol"],
            price=float(t["lastPrice"]),
            change_24h_pct=float(t["priceChangePercent"]),
            volume_24h=float(t["quoteVolume"]),
            high_24h=float(t["highPrice"]),
            low_24h=float(t["lowPrice"]),
        )
        for t in data
    ]


@api.get("/signals", response_model=List[Signal])
async def get_signals(
    status: Optional[str] = Query(None),
    direction: Optional[str] = Query(None),
    trade_type: Optional[str] = Query(None),
    symbol: Optional[str] = Query(None),
    strategy: Optional[str] = Query(None, description="ICT or PREMIUM"),
    min_confidence: int = Query(0, ge=0, le=100),
    limit: int = Query(60, ge=1, le=200),
    live: bool = Query(True, description="Attach current price / distance-to-SL"),
):
    q: dict = {}
    if status:
        q["status"] = status
    if direction:
        q["direction"] = direction
    if trade_type:
        q["trade_type"] = trade_type
    if symbol:
        q["symbol"] = symbol
    if strategy:
        q["strategy"] = strategy
    if min_confidence:
        q["confidence"] = {"$gte": min_confidence}

    docs = await signals_col.find(q, {"_id": 0}).sort("created_at", -1).to_list(limit)
    sigs = [_sig_from_doc(d) for d in docs]
    if live:
        sigs = await _augment_signals(sigs)
    return sigs


@api.get("/signals/{signal_id}", response_model=Signal)
async def get_signal(signal_id: str):
    doc = await signals_col.find_one({"id": signal_id}, {"_id": 0})
    if not doc:
        raise HTTPException(404, "Signal not found")
    sig = _sig_from_doc(doc)
    (sig,) = await _augment_signals([sig])
    return sig


class ScanResponse(BaseModel):
    generated: int
    signals: List[Signal]


@api.post("/signals/scan", response_model=ScanResponse)
async def manual_scan():
    await _resolve_active_signals()
    fresh = await _scan_once()
    return ScanResponse(generated=len(fresh), signals=fresh)


@api.post("/signals/scan/premium", response_model=ScanResponse)
async def manual_scan_premium():
    fresh = await _scan_premium_once()
    return ScanResponse(generated=len(fresh), signals=fresh)


@api.post("/signals/scan/astro", response_model=ScanResponse)
async def manual_scan_astro():
    fresh = await _scan_astro_once()
    return ScanResponse(generated=len(fresh), signals=fresh)


@api.get("/cosmic", response_model=CosmicContext)
async def cosmic():
    return cosmic_context()


class HistoryPoint(BaseModel):
    date: str            # YYYY-MM-DD
    total: int
    wins: int
    losses: int
    win_rate: float


class HistoryResponse(BaseModel):
    curve: List[HistoryPoint]
    by_pair: List[dict]
    by_strategy: List[dict]


@api.get("/history", response_model=HistoryResponse)
async def history(days: int = Query(14, ge=1, le=90),
                  strategy: Optional[str] = Query(None)):
    now = datetime.now(timezone.utc)
    since_iso = (now - timedelta(days=days)).isoformat()
    q: dict = {"created_at": {"$gte": since_iso},
               "status": {"$in": ["TP1_HIT", "TP2_HIT", "TP3_HIT", "SL_HIT", "EXPIRED"]}}
    if strategy:
        q["strategy"] = strategy
    docs = await signals_col.find(q, {"_id": 0}).to_list(5000)

    # Daily curve
    daily: dict = {}
    for d in docs:
        day = d["created_at"][:10]
        row = daily.setdefault(day, {"total": 0, "wins": 0, "losses": 0})
        row["total"] += 1
        if d["status"] in ("TP1_HIT", "TP2_HIT", "TP3_HIT"):
            row["wins"] += 1
        elif d["status"] == "SL_HIT":
            row["losses"] += 1

    curve: List[HistoryPoint] = []
    for i in range(days):
        day = (now - timedelta(days=days - 1 - i)).date().isoformat()
        row = daily.get(day, {"total": 0, "wins": 0, "losses": 0})
        resolved = row["wins"] + row["losses"]
        wr = round((row["wins"] / resolved) * 100.0, 1) if resolved else 0.0
        curve.append(HistoryPoint(
            date=day, total=row["total"],
            wins=row["wins"], losses=row["losses"], win_rate=wr,
        ))

    # By pair
    by_pair_map: dict = {}
    for d in docs:
        r = by_pair_map.setdefault(d["symbol"], {"total": 0, "wins": 0, "losses": 0})
        r["total"] += 1
        if d["status"] in ("TP1_HIT", "TP2_HIT", "TP3_HIT"):
            r["wins"] += 1
        elif d["status"] == "SL_HIT":
            r["losses"] += 1
    by_pair = sorted(
        [
            {
                "symbol": k,
                **v,
                "win_rate": round((v["wins"] / (v["wins"] + v["losses"])) * 100.0, 1)
                if (v["wins"] + v["losses"]) else 0.0,
            }
            for k, v in by_pair_map.items()
        ],
        key=lambda x: (x["win_rate"], x["total"]),
        reverse=True,
    )[:20]

    # By strategy
    by_strat_map: dict = {}
    for d in docs:
        s = d.get("strategy") or "ICT"
        r = by_strat_map.setdefault(s, {"total": 0, "wins": 0, "losses": 0})
        r["total"] += 1
        if d["status"] in ("TP1_HIT", "TP2_HIT", "TP3_HIT"):
            r["wins"] += 1
        elif d["status"] == "SL_HIT":
            r["losses"] += 1
    by_strategy = [
        {
            "strategy": k,
            **v,
            "win_rate": round((v["wins"] / (v["wins"] + v["losses"])) * 100.0, 1)
            if (v["wins"] + v["losses"]) else 0.0,
        }
        for k, v in by_strat_map.items()
    ]

    return HistoryResponse(curve=curve, by_pair=by_pair, by_strategy=by_strategy)


@api.get("/candles/{symbol}")
async def candles(symbol: str, interval: str = "1h", limit: int = 60):
    """Return raw OHLCV candles for a symbol – used by the chart in signal detail."""
    if limit < 5 or limit > 500:
        raise HTTPException(400, "limit must be between 5 and 500")
    try:
        kl = await binance.klines(symbol, interval, limit=limit)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"binance failed: {e}")
    return [
        {"t": k[0], "o": k[1], "h": k[2], "l": k[3], "c": k[4], "v": k[5]}
        for k in kl
    ]


class DailyReportPreview(BaseModel):
    summary: dict
    text: str


@api.get("/reports/daily/preview", response_model=DailyReportPreview)
async def daily_report_preview():
    summary = await build_daily_summary(db)
    text = format_daily_report_msg(summary)
    return DailyReportPreview(summary=summary, text=text)


@api.post("/reports/daily/send")
async def daily_report_send():
    summary = await build_daily_summary(db)
    text = format_daily_report_msg(summary)
    n = await tg.broadcast(db, text)
    return {"sent": n, "summary": summary}


@api.get("/stats", response_model=SignalStats)
async def stats():
    now = datetime.now(timezone.utc)
    today_iso = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    week_iso = (now - timedelta(days=7)).isoformat()
    month_iso = (now - timedelta(days=30)).isoformat()

    def _wr_query(since_iso: str) -> dict:
        return {
            "created_at": {"$gte": since_iso},
            "status": {"$in": ["TP1_HIT", "TP2_HIT", "TP3_HIT", "SL_HIT"]},
        }

    total_today = await signals_col.count_documents({"created_at": {"$gte": today_iso}})
    active_count = await signals_col.count_documents({"status": "ACTIVE"})
    total_signals = await signals_col.count_documents({})
    ict_active = await signals_col.count_documents({"status": "ACTIVE", "strategy": "ICT"})
    premium_active = await signals_col.count_documents({"status": "ACTIVE", "strategy": "PREMIUM"})
    astro_active = await signals_col.count_documents({"status": "ACTIVE", "strategy": "ASTRO"})

    week_docs = await signals_col.find(_wr_query(week_iso), {"status": 1, "_id": 0}).to_list(2000)
    month_docs = await signals_col.find(_wr_query(month_iso), {"status": 1, "_id": 0}).to_list(4000)

    def _wr(docs: list) -> float:
        if not docs:
            return 0.0
        wins = sum(1 for d in docs if d["status"] in ("TP1_HIT", "TP2_HIT", "TP3_HIT"))
        return round((wins / len(docs)) * 100.0, 1)

    best_pair = None
    week_full = await signals_col.find(
        {"created_at": {"$gte": week_iso}, "status": {"$in": ["TP1_HIT", "TP2_HIT", "TP3_HIT"]}},
        {"symbol": 1, "_id": 0},
    ).to_list(500)
    if week_full:
        best_pair = Counter(d["symbol"] for d in week_full).most_common(1)[0][0]

    rr_docs = await signals_col.find({}, {"risk_reward_2": 1, "_id": 0}).to_list(500)
    avg_rr = round(sum(d.get("risk_reward_2", 0) for d in rr_docs) / len(rr_docs), 2) if rr_docs else 0.0

    return SignalStats(
        total_today=total_today,
        active_count=active_count,
        win_rate_7d=_wr(week_docs),
        win_rate_30d=_wr(month_docs),
        total_signals=total_signals,
        best_pair_7d=best_pair,
        avg_rr=avg_rr,
        premium_active=premium_active,
        ict_active=ict_active,
        astro_active=astro_active,
    )


class KillZoneResp(BaseModel):
    active_zone: Optional[str]
    is_active: bool
    utc_hour: int
    next_zone: str
    sessions: List[dict]


@api.get("/kill-zone", response_model=KillZoneResp)
async def kill_zone():
    now = datetime.now(timezone.utc)
    h = now.hour
    sessions = [
        {"name": "Asian",    "start": 0,  "end": 4,  "active": 0 <= h < 4},
        {"name": "London",   "start": 7,  "end": 10, "active": 7 <= h < 10},
        {"name": "New York", "start": 12, "end": 16, "active": 12 <= h < 16},
    ]
    active = next((s["name"] for s in sessions if s["active"]), None)
    if h < 7:
        nxt = "London"
    elif h < 12:
        nxt = "New York"
    else:
        nxt = "Asian"
    return KillZoneResp(
        active_zone=active,
        is_active=bool(active),
        utc_hour=h,
        next_zone=nxt,
        sessions=sessions,
    )


# --- Telegram ---------------------------------------------------------------

@api.get("/telegram/status", response_model=TelegramStatus)
async def telegram_status():
    info = await tg.get_bot_info() if tg.is_configured() else None
    subs = await db["telegram_subscribers"].find({}, {"_id": 0}).to_list(200)
    return TelegramStatus(
        bot_configured=tg.is_configured(),
        bot_username=info.get("username") if info else None,
        subscriber_count=len([s for s in subs if s.get("enabled")]),
        subscribers=subs,
    )


class TelegramTestReq(BaseModel):
    chat_id: Optional[str] = None


@api.post("/telegram/refresh")
async def telegram_refresh():
    """Poll Telegram once now — used by the frontend after user clicks Start."""
    new = await tg.poll_updates(db)
    return {"new_subscribers": len(new), "subscribers": new}


@api.post("/telegram/test")
async def telegram_test(req: TelegramTestReq):
    if not tg.is_configured():
        raise HTTPException(400, "Telegram bot not configured")
    subs = await db["telegram_subscribers"].find(
        {"enabled": True} if not req.chat_id else {"chat_id": req.chat_id},
        {"chat_id": 1, "_id": 0},
    ).to_list(200)
    n = 0
    for s in subs:
        ok = await tg.send(
            s["chat_id"],
            "🧪 <b>Test alert</b> — Telegram wiring is working. You'll receive live setups the moment they fire.",
        )
        if ok:
            n += 1
    return {"sent": n}


@api.post("/telegram/unsubscribe/{chat_id}")
async def telegram_unsubscribe(chat_id: str):
    r = await db["telegram_subscribers"].delete_one({"chat_id": chat_id})
    return {"deleted": r.deleted_count}


app.include_router(api)
