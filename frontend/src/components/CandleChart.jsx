import React, { useEffect, useState } from "react";
import { fetchCandles } from "../lib/api";

/**
 * Lightweight SVG candlestick chart with entry/SL/TP horizontal lines.
 * No new dependency — recharts alone can't do candles cleanly, so we render
 * plain SVG.  Fetches N candles matching the signal's own timeframe.
 */
export default function CandleChart({ signal, width = 720, height = 260, limit = 60 }) {
  const [candles, setCandles] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!signal) return;
    let alive = true;
    setLoading(true);
    fetchCandles(signal.symbol, signal.timeframe, limit)
      .then((c) => { if (alive) { setCandles(c); setLoading(false); } })
      .catch(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [signal, limit]);

  if (!signal) return null;
  if (loading) {
    return (
      <div className="surface-2 rounded-sm p-4 h-[260px] flex items-center justify-center text-slate-500 text-xs">
        Loading candles…
      </div>
    );
  }
  if (!candles.length) {
    return (
      <div className="surface-2 rounded-sm p-4 h-[260px] flex items-center justify-center text-slate-500 text-xs">
        No candle data
      </div>
    );
  }

  const padTop = 18, padBot = 24, padLeft = 4, padRight = 60;
  const innerW = width - padLeft - padRight;
  const innerH = height - padTop - padBot;

  const highs = candles.map((c) => c.h);
  const lows = candles.map((c) => c.l);
  const minY = Math.min(...lows, signal.stop_loss, signal.tp1, signal.tp2, signal.tp3, signal.entry);
  const maxY = Math.max(...highs, signal.stop_loss, signal.tp1, signal.tp2, signal.tp3, signal.entry);
  const range = maxY - minY || 1;
  const yPx = (v) => padTop + innerH - ((v - minY) / range) * innerH;

  const candleW = innerW / candles.length;
  const bodyW = Math.max(2, candleW * 0.65);

  const digits = signal.entry >= 1000 ? 2 : signal.entry >= 1 ? 3 : 5;
  const fmt = (n) => n.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });

  const levels = [
    { y: signal.entry,     label: "ENTRY", color: "#4EA1FF" },
    { y: signal.stop_loss, label: "SL",    color: "#FF3B30" },
    { y: signal.tp1,       label: "TP1",   color: "#00E676" },
    { y: signal.tp2,       label: "TP2",   color: "#00E676" },
    { y: signal.tp3,       label: "TP3",   color: "#00E676" },
  ];

  return (
    <div className="surface-2 rounded-sm p-3" data-testid={`candle-chart-${signal.symbol}`}>
      <svg width="100%" height={height} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
        {/* subtle grid */}
        {[0.25, 0.5, 0.75].map((t) => (
          <line key={t} x1={padLeft} x2={width - padRight} y1={padTop + innerH * t} y2={padTop + innerH * t}
                stroke="#222b36" strokeDasharray="2 4" strokeWidth="1" />
        ))}

        {/* candles */}
        {candles.map((c, i) => {
          const x = padLeft + i * candleW + (candleW - bodyW) / 2;
          const up = c.c >= c.o;
          const fill = up ? "#00E676" : "#FF3B30";
          const openY = yPx(c.o), closeY = yPx(c.c);
          const highY = yPx(c.h), lowY = yPx(c.l);
          const bodyTop = Math.min(openY, closeY);
          const bodyH = Math.max(1, Math.abs(closeY - openY));
          const centerX = x + bodyW / 2;
          return (
            <g key={i}>
              <line x1={centerX} x2={centerX} y1={highY} y2={lowY} stroke={fill} strokeWidth="1" />
              <rect x={x} y={bodyTop} width={bodyW} height={bodyH} fill={fill} opacity={up ? 0.9 : 0.9} />
            </g>
          );
        })}

        {/* levels */}
        {levels.map((lvl, i) => {
          const y = yPx(lvl.y);
          return (
            <g key={i}>
              <line x1={padLeft} x2={width - padRight} y1={y} y2={y}
                    stroke={lvl.color} strokeDasharray="4 4" strokeWidth="1" opacity="0.9" />
              <rect x={width - padRight + 2} y={y - 8} width={padRight - 4} height={16} fill={lvl.color} opacity="0.15" />
              <text x={width - padRight + 6} y={y + 4}
                    fontFamily="JetBrains Mono, monospace" fontSize="10"
                    fill={lvl.color} style={{ letterSpacing: "-0.02em" }}>
                {lvl.label} {fmt(lvl.y)}
              </text>
            </g>
          );
        })}

        {/* min/max labels */}
        <text x={4} y={padTop + 4} fontFamily="JetBrains Mono, monospace" fontSize="9" fill="#5b6474">{fmt(maxY)}</text>
        <text x={4} y={height - 8} fontFamily="JetBrains Mono, monospace" fontSize="9" fill="#5b6474">{fmt(minY)}</text>
      </svg>
      <div className="mt-2 flex items-center justify-between text-[10px] font-mono-num text-slate-500">
        <span>{signal.symbol} · {signal.timeframe.toUpperCase()} · last {candles.length} candles</span>
        <span>Live from Binance</span>
      </div>
    </div>
  );
}
