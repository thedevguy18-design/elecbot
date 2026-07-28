import React, { useEffect, useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { History, TrendingUp } from "lucide-react";
import { fetchHistory } from "../lib/api";
import { pairLabel } from "../lib/format";

/** Backtest / history panel — daily win-rate curve + top pairs + by-strategy breakdown. */
export default function HistoryPanel({ strategy }) {
  const [days, setDays] = useState(14);
  const [data, setData] = useState({ curve: [], by_pair: [], by_strategy: [] });

  useEffect(() => {
    let alive = true;
    fetchHistory(days, strategy)
      .then((d) => { if (alive) setData(d); })
      .catch(() => {});
    return () => { alive = false; };
  }, [days, strategy]);

  const totalResolved = data.by_strategy.reduce((a, b) => a + (b.wins + b.losses), 0);
  const totalWins = data.by_strategy.reduce((a, b) => a + b.wins, 0);
  const overallWR = totalResolved ? Math.round((totalWins / totalResolved) * 1000) / 10 : 0;

  return (
    <div className="surface rounded-sm p-4" data-testid="history-panel">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <History size={14} strokeWidth={1.75} className="text-brand-blue" />
          <span className="overline">Backtest · last {days} days</span>
        </div>
        <div className="flex items-center gap-1">
          {[7, 14, 30, 60].map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`px-2 h-6 rounded-sm text-[11px] font-mono-num transition-colors duration-200 ${
                d === days ? "bg-brand-blue/15 text-white border border-brand-blue/30" : "text-slate-500 hover:text-white"
              }`}
              data-testid={`history-days-${d}`}
            >{d}d</button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Resolved</div>
          <div className="font-mono-num font-bold text-white text-lg">{totalResolved}</div>
        </div>
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Overall win rate</div>
          <div className={`font-mono-num font-bold text-lg ${overallWR >= 55 ? "text-brand-green" : "text-white"}`}>{overallWR}%</div>
        </div>
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Wins</div>
          <div className="font-mono-num font-bold text-brand-green text-lg">{totalWins}</div>
        </div>
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Losses</div>
          <div className="font-mono-num font-bold text-brand-red text-lg">{totalResolved - totalWins}</div>
        </div>
      </div>

      {/* Win-rate curve */}
      <div className="surface-2 rounded-sm p-3 mb-4">
        <div className="overline mb-2 flex items-center gap-1.5"><TrendingUp size={11} strokeWidth={1.75} /> Daily win rate</div>
        <div style={{ width: "100%", height: 160 }}>
          <ResponsiveContainer>
            <AreaChart data={data.curve} margin={{ top: 4, right: 8, bottom: 0, left: -12 }}>
              <defs>
                <linearGradient id="wrGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#00E676" stopOpacity={0.4} />
                  <stop offset="100%" stopColor="#00E676" stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="date" tick={{ fill: "#5b6474", fontFamily: "JetBrains Mono", fontSize: 9 }}
                     tickFormatter={(d) => d.slice(5)} axisLine={false} tickLine={false} />
              <YAxis tick={{ fill: "#5b6474", fontFamily: "JetBrains Mono", fontSize: 9 }}
                     domain={[0, 100]} axisLine={false} tickLine={false} width={30} />
              <Tooltip
                contentStyle={{ background: "#111418", border: "1px solid #222b36", borderRadius: 3, fontSize: 11 }}
                labelStyle={{ color: "#8a94a6", fontFamily: "JetBrains Mono" }}
                formatter={(v) => [`${v}%`, "Win rate"]}
              />
              <Area dataKey="win_rate" type="monotone" stroke="#00E676" strokeWidth={1.75} fill="url(#wrGrad)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Strategy + Pair breakdown */}
      <div className="grid md:grid-cols-2 gap-3">
        <div className="surface-2 rounded-sm p-3">
          <div className="overline mb-2">Per strategy</div>
          <div className="flex flex-col gap-2">
            {data.by_strategy.length === 0 && <div className="text-xs text-slate-500">No resolved signals yet.</div>}
            {data.by_strategy.map((s) => (
              <div key={s.strategy} className="flex items-center justify-between text-xs" data-testid={`history-strat-${s.strategy}`}>
                <div className="font-display font-semibold text-white text-sm">{s.strategy}</div>
                <div className="flex items-center gap-3 font-mono-num">
                  <span className="text-slate-500">{s.total} sig</span>
                  <span className="text-brand-green">{s.wins}W</span>
                  <span className="text-brand-red">{s.losses}L</span>
                  <span className={`font-bold w-12 text-right ${s.win_rate >= 55 ? "text-brand-green" : "text-white"}`}>{s.win_rate}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="surface-2 rounded-sm p-3">
          <div className="overline mb-2">Top pairs</div>
          <div className="flex flex-col gap-1.5 max-h-[220px] overflow-y-auto">
            {data.by_pair.length === 0 && <div className="text-xs text-slate-500">No resolved signals yet.</div>}
            {data.by_pair.map((p) => (
              <div key={p.symbol} className="flex items-center justify-between text-xs" data-testid={`history-pair-${p.symbol}`}>
                <div className="font-mono-num text-slate-200">{pairLabel(p.symbol).replace(" / USDT", "")}</div>
                <div className="flex items-center gap-3 font-mono-num">
                  <span className="text-slate-500 w-10 text-right">{p.total}</span>
                  <span className="text-brand-green w-6 text-right">{p.wins}</span>
                  <span className="text-brand-red w-6 text-right">{p.losses}</span>
                  <span className={`font-bold w-12 text-right ${p.win_rate >= 55 ? "text-brand-green" : "text-white"}`}>{p.win_rate}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
