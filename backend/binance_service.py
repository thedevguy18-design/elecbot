"""Async wrapper around Binance public REST endpoints.

We only touch the public endpoints:
  - /api/v3/klines           (OHLCV candles)
  - /api/v3/ticker/24hr      (24h stats)
  - /api/v3/ticker/price     (last price)
No API key required.
"""
from __future__ import annotations

from typing import List, Dict, Any, Optional
import httpx
import logging

log = logging.getLogger(__name__)

BINANCE_BASE = "https://data-api.binance.vision"

# Curated list of top spot pairs to scan.
DEFAULT_SYMBOLS: List[str] = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "LINKUSDT", "DOTUSDT",
    "LTCUSDT", "TRXUSDT", "ATOMUSDT", "NEARUSDT", "APTUSDT",
    "ARBUSDT", "OPUSDT", "SUIUSDT", "TONUSDT", "INJUSDT",
]


class BinanceClient:
    """Thin async client. One shared httpx.AsyncClient reused per app."""

    def __init__(self) -> None:
        self._client: Optional[httpx.AsyncClient] = None

    async def _get(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=BINANCE_BASE,
                timeout=15.0,
                headers={"User-Agent": "ict-signals/1.0"},
            )
        return self._client

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    async def klines(self, symbol: str, interval: str, limit: int = 200) -> List[List[float]]:
        """Return OHLCV candles [[open_time, o, h, l, c, v, close_time, ...], ...].

        Values are floats where applicable.
        """
        cli = await self._get()
        r = await cli.get("/api/v3/klines", params={
            "symbol": symbol, "interval": interval, "limit": limit,
        })
        r.raise_for_status()
        raw = r.json()
        out: List[List[float]] = []
        for k in raw:
            out.append([
                int(k[0]),         # open_time
                float(k[1]),       # open
                float(k[2]),       # high
                float(k[3]),       # low
                float(k[4]),       # close
                float(k[5]),       # volume
                int(k[6]),         # close_time
            ])
        return out

    async def ticker_24h(self, symbols: List[str]) -> List[Dict[str, Any]]:
        """Return 24h ticker for a list of symbols."""
        cli = await self._get()
        # Binance supports `symbols=["BTCUSDT","ETHUSDT"]` (JSON string, no spaces)
        param = "[" + ",".join(f'"{s}"' for s in symbols) + "]"
        r = await cli.get("/api/v3/ticker/24hr", params={"symbols": param})
        r.raise_for_status()
        return r.json()

    async def last_price(self, symbol: str) -> float:
        cli = await self._get()
        r = await cli.get("/api/v3/ticker/price", params={"symbol": symbol})
        r.raise_for_status()
        return float(r.json()["price"])
