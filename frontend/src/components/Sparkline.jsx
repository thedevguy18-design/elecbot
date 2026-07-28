import React from "react";
import { Line, LineChart, ResponsiveContainer, YAxis } from "recharts";

/** Deterministic pseudo-random sparkline built from signal levels so the
 * mini-chart always matches the direction/entry/tps of a signal.  Not real
 * market data — purely a visual sparkline for at-a-glance direction.
 */
const buildSeries = ({ direction, entry, stop_loss, tp3, seed = 1 }) => {
  const n = 24;
  const points = [];
  const target = direction === "LONG" ? tp3 : tp3;
  const start = direction === "LONG" ? stop_loss : stop_loss;
  // Straight-ish drift from SL side to TP side with noise
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    const base = start + (target - start) * (t * 0.85);
    const noise = Math.sin((i + seed) * 1.7) * (entry * 0.004);
    points.push({ x: i, y: base + noise });
  }
  points.push({ x: n, y: entry });
  return points;
};

export default function Sparkline({ signal, width = 120, height = 40 }) {
  if (!signal) return null;
  const isLong = signal.direction === "LONG";
  const stroke = isLong ? "#00E676" : "#FF3B30";
  const data = buildSeries({ ...signal, seed: signal.id.charCodeAt(0) || 1 });

  return (
    <div
      style={{ width, height, minWidth: width, minHeight: height }}
      data-testid={`sparkline-${signal.symbol}`}
    >
      <ResponsiveContainer width={width} height={height}>
        <LineChart data={data} margin={{ top: 4, right: 2, bottom: 2, left: 2 }}>
          <YAxis hide domain={["dataMin", "dataMax"]} />
          <Line
            dataKey="y"
            type="monotone"
            stroke={stroke}
            strokeWidth={1.75}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
