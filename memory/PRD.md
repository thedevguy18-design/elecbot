# ICT Crypto Signals AI — PRD

**Last updated:** 2026-07-28

## Original Problem Statement
> "i want an ai agent which provides me Crypto trading signals... your are an trading expert... i want to use ICT complex statregies... and want at least 4 signal per day... it can be scalping like in 30 mins target hits..."

Iteration-2 asks (Telegram alerts, timeframe/ETA/leverage per signal, realtime data + exit notifications, Premium tab with SMC + Dual-AI, futures execution focus).

Iteration-3 asks (Auto-BE nudge on TP1, daily 22:30 PKT summary, Astrology / Waqar-Zaka style tab, Backtest history, Candlestick chart, optional expert opinions).

## Users
Retail futures scalpers who follow ICT / SMC methodology, want Telegram push alerts, tight SL + high leverage, plus discretionary alpha ideas.

## Core Requirements (static)
- 3 strategies with independent scanners:
  - **ICT Standard** – 20 pairs · 5m / 15m / 1h
  - **Premium (SMC + Dual-AI)** – 4H · 1H · 15M alignment + Claude & GPT-5.2 both ≥ 7/10
  - **Cosmic + Alpha** – Waqar-Zaka style mid-cap ETH/SOL ecosystem + moon/mercury bias · 1h / 4h · TP3 widened to 6R (labelled experimental)
- Tight SL (< 3% risk), 1.5 : 2.5 : 4 R:R (ICT/Premium), 1.5 : 2.5 : 6 (Cosmic)
- Kill-zone awareness (Asian / London / New York)
- Live-price augment on every signal (current_price, distance_to_sl_pct, danger)
- Telegram bot `@elix_tradingbot` with auto chat-id detection
- Alerts on: **new signal · TP hit · Auto-BE nudge (TP1) · SL hit · SL warning · daily 22:30 PKT recap**
- Futures execution hints: suggested leverage, position size %, expected duration
- Candlestick chart in signal detail with entry/SL/TP lines
- Backtest / history endpoint + panel with daily win-rate curve

## Architecture
- **Backend** (FastAPI · Motor/Mongo · httpx → data-api.binance.vision)
  - `ict_engine.py`, `smc_engine.py`, `astro_engine.py`, `dual_ai_grader.py`
  - `ai_reasoner.py` (Claude Sonnet 4.5 brief) + `reports.py::expert_take` (GPT-5.2 discretionary view)
  - `telegram_service.py` — /getUpdates polling + broadcast
  - `reports.py` — daily-summary generation + BE-nudge / daily-report formatters
  - `execution_hints.py` — leverage / size / ETA
  - 7 background loops: ICT (5m), Premium (15m), Astro (30m), Exit-monitor (30s), TG-poll (15s), Daily-report (60s check for 17:30 UTC), Seed-boot (once)
- **Frontend** (React 19 · Tailwind · shadcn Tabs/Dialog/Select · Recharts AreaChart · custom SVG candlestick · Sonner · framer-CSS)

## Endpoints
`GET /prices` · `GET /signals` (strategy, status, direction, trade_type, symbol, min_confidence, live) · `GET /signals/{id}` · `POST /signals/scan` · `POST /signals/scan/premium` · `POST /signals/scan/astro` · `GET /stats` · `GET /kill-zone` · `GET /cosmic` · `GET /history` · `GET /candles/{symbol}` · `GET /reports/daily/preview` · `POST /reports/daily/send` · `GET|POST /telegram/*`

## What's been implemented
### v1
- Full ICT engine (20 pairs), KPI stats, Kill Zone card, Filter bar, Signal cards + sparkline + AI brief + detail modal.
- 11/11 backend pytest.

### v2 (Telegram + Premium + Realtime + Execution)
- Telegram bot with auto chat-id detect, push on new/exit/near-SL/expiry.
- Premium tab — SMC Elite multi-TF + Dual-AI consensus (Claude + GPT-5.2 ≥ 7/10 each).
- Live-price augment on every signal (current_price, distance_to_sl_pct, danger).
- Execution hints on every signal: suggested_leverage (3-50x, capped by trade type + boosted by confidence), position_size_pct, expected_duration.
- 19/19 backend pytest.

### v3 (Auto-BE + Daily Recap + Cosmic + Backtest + Candle Chart + Expert Take)
- **Auto-BE nudge** — extra Telegram push on TP1 hit ("Move stop to break-even now") deduped per signal.
- **Daily 22:30 PKT recap** — background loop fires at 17:30 UTC · summarises today's signals (total / wins / losses / active / win-rate / best pair / by-strategy) · broadcasts via Telegram.
- **Cosmic + Alpha tab** — real moon phase (Julian-day maths), 2026 Mercury retrograde windows, numerology · Waqar-Zaka playbook (mid-cap ETH/SOL universe · 1h/4h · TP3=6R). Labeled experimental.
- **Backtest panel** — Recharts AreaChart of daily win-rate + top-pairs + by-strategy · 7/14/30/60d ranges.
- **Candlestick chart** in signal detail (custom SVG, no new dep) with entry/SL/TP lines drawn.
- **Expert Take** — GPT-5.2 discretionary-trader angle stored on every signal (nullable).
- 36/36 backend pytest across all iterations.

## Prioritized backlog
- **P1** — Extract server.py into `scanner.py` + router modules (approaching split threshold).
- **P1** — Persist `_be_nudged_ids` / `_warned_ids` in Mongo for durability across restarts.
- **P1** — WebSocket price feed instead of REST polling.
- **P2** — Per-user Telegram prefs (mute pairs, only Premium, quiet hours).
- **P2** — Align daily-report window to PKT calendar day (currently rolling 24h).
- **P2** — Candlestick cache per (symbol, tf, limit) to avoid re-fetch on every modal open.
- **P2** — Recompute `avg_rr` from realised outcomes rather than ladder default.
- **P3** — Parallel AI calls (asyncio.gather ai_reasoning + expert_take + tg broadcast) in scan loops.
- **P3** — Auth (Emergent Google) + per-user watchlist / preferences.
- **P3** — Alpha-model that learns per-pair which ICT concepts historically produced wins.
- **P3** — News feed / on-chain flow (CryptoPanic / whale alerts).
- **P3** — Voice alerts via ElevenLabs for high-conviction signals.

## Next Task List
- User accounts + watchlist persistence.
- WebSocket price feed.
- Per-user Telegram preferences (quiet hours, mute pairs).
