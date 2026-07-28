import React from "react";
import {
  AlertTriangle, ArrowDownRight, ArrowUpRight, Clock, Gem, Layers,
  Sparkles, TrendingUp, Zap,
} from "lucide-react";
import Sparkline from "./Sparkline";
import { fmtPrice, fmtPct, fmtRelTime, pairLabel, statusLabel, statusTone } from "../lib/format";

const TypeBadge = ({ type }) => {
  const tone = type === "Scalp" ? "chip-gold" : type === "Swing" ? "chip-green" : "chip";
  return <span className={`chip ${tone}`} data-testid={`type-badge-${type}`}>{type}</span>;
};

const StrategyBadge = ({ strategy }) => {
  if (strategy === "PREMIUM") return <span className="chip chip-gold"><Gem size={10} strokeWidth={2} /> PREMIUM</span>;
  if (strategy === "ASTRO")   return <span className="chip chip-violet">✦ COSMIC</span>;
  return <span className="chip"><Zap size={10} strokeWidth={2} /> ICT</span>;
};

const Metric = ({ label, value, tone = "text-white", testid }) => (
  <div className="flex flex-col gap-0.5 min-w-0" data-testid={testid}>
    <span className="overline text-[9px]">{label}</span>
    <span className={`font-mono-num text-[13px] sm:text-sm font-semibold truncate ${tone}`}>{value}</span>
  </div>
);

export default function SignalCard({ signal, onOpen }) {
  if (!signal) return null;
  const isLong = signal.direction === "LONG";
  const dirTone = isLong ? "text-brand-green" : "text-brand-red";
  const DirIcon = isLong ? ArrowUpRight : ArrowDownRight;
  const isDanger = signal.danger;

  const dirBgStyle = isLong
    ? { background: "linear-gradient(180deg, rgba(0,230,118,0.20), rgba(0,230,118,0.05))",
        boxShadow: "inset 1px 1px 0 rgba(0,230,118,0.25), 3px 3px 8px rgba(0,0,0,0.35)" }
    : { background: "linear-gradient(180deg, rgba(255,59,72,0.20), rgba(255,59,72,0.05))",
        boxShadow: "inset 1px 1px 0 rgba(255,59,72,0.28), 3px 3px 8px rgba(0,0,0,0.35)" };

  return (
    <div
      className={`clay clay-hover rise-in cursor-pointer p-4 sm:p-5 ${isDanger ? "ring-1 ring-brand-red/30" : ""}`}
      onClick={() => onOpen?.(signal)}
      data-testid={`signal-card-${signal.symbol}`}
    >
      {/* Header row */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-11 h-11 rounded-2xl flex items-center justify-center shrink-0" style={dirBgStyle}>
            <DirIcon size={20} strokeWidth={2} className={dirTone} />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="font-display font-bold text-[17px] tracking-tight text-white truncate">
                {pairLabel(signal.symbol)}
              </span>
              <span className={`font-mono-num text-[11px] font-bold ${dirTone}`}>{signal.direction}</span>
              <StrategyBadge strategy={signal.strategy} />
            </div>
            <div className="flex items-center gap-1.5 mt-1 text-[10px] text-slate-400 font-mono-num flex-wrap">
              <span className="flex items-center gap-1"><Layers size={10} /> {signal.timeframe.toUpperCase()}</span>
              <span>·</span>
              <span className="flex items-center gap-1"><Clock size={10} /> {fmtRelTime(signal.created_at)}</span>
              <span>·</span>
              <span>ETA {signal.expected_duration}</span>
              {signal.status !== "ACTIVE" && (
                <>
                  <span>·</span>
                  <span className={statusTone(signal.status)}>{statusLabel(signal.status)}</span>
                </>
              )}
            </div>
          </div>
        </div>

        <div className="flex flex-col items-end gap-1 shrink-0">
          <TypeBadge type={signal.trade_type} />
          <div className="text-right">
            <div className="overline text-[9px]">Confidence</div>
            <div
              className={`font-mono-num text-xl font-black ${
                signal.confidence >= 80 ? "text-brand-green"
                  : signal.confidence >= 65 ? "text-brand-blue" : "text-white"
              }`}
              data-testid={`confidence-${signal.symbol}`}
            >
              {signal.confidence}%
            </div>
          </div>
        </div>
      </div>

      {/* Live price strip (inset) */}
      {signal.current_price != null && (
        <div className="mt-3 clay-inset px-3 py-2 flex items-center justify-between text-[11px] font-mono-num">
          <span className="overline text-[9px]">Live</span>
          <div className="flex items-center gap-3">
            <span className="text-white">{fmtPrice(signal.current_price)}</span>
            <span className={signal.distance_to_sl_pct < 0.3 ? "text-brand-red" : "text-slate-400"}>
              SL {fmtPct(signal.distance_to_sl_pct)}
            </span>
            <span className="text-brand-green">TP1 {fmtPct(signal.distance_to_tp1_pct)}</span>
            {isDanger && (
              <span className="flex items-center gap-1 text-brand-red">
                <AlertTriangle size={11} strokeWidth={2.25} /> EXIT
              </span>
            )}
          </div>
        </div>
      )}

      {/* Levels */}
      <div className="mt-3 grid grid-cols-5 gap-2 sm:gap-3 items-end">
        <Metric label="Entry" value={fmtPrice(signal.entry)} testid={`entry-${signal.symbol}`} />
        <Metric label="Stop" value={fmtPrice(signal.stop_loss)} tone="text-brand-red" testid={`sl-${signal.symbol}`} />
        <Metric label="TP1" value={fmtPrice(signal.tp1)} tone="text-brand-green" />
        <Metric label="TP2" value={fmtPrice(signal.tp2)} tone="text-brand-green" />
        <Metric label="TP3" value={fmtPrice(signal.tp3)} tone="text-brand-green" />
      </div>

      {/* Meta row */}
      <div className="mt-3 flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2.5 text-[11px] flex-wrap">
          <div className="flex items-center gap-1 text-slate-300">
            <TrendingUp size={12} strokeWidth={2} />
            <span className="font-mono-num">R:R</span>
            <span className="font-mono-num text-white font-semibold">
              {signal.risk_reward_1}·{signal.risk_reward_2}·{signal.risk_reward_3}
            </span>
          </div>
          <span className="text-slate-500 font-mono-num">Risk <span className="text-white">{signal.risk_pct}%</span></span>
          <span className="text-slate-500 font-mono-num">Lev <span className="text-brand-yellow font-bold">{signal.suggested_leverage}x</span></span>
        </div>
        <Sparkline signal={signal} width={100} height={30} />
      </div>

      {/* Concepts */}
      <div className="mt-3 flex items-center flex-wrap gap-1.5" data-testid={`concepts-${signal.symbol}`}>
        {signal.concepts.slice(0, 6).map((c) => (
          <span key={c.name} className="chip" title={c.detail}>{c.label}</span>
        ))}
        {signal.concepts.length > 6 && (
          <span className="chip">+{signal.concepts.length - 6}</span>
        )}
      </div>

      {/* AI grades if premium */}
      {signal.ai_grades && signal.ai_grades.length > 0 && (
        <div className="mt-3 flex items-center gap-2 text-[11px] font-mono-num">
          <span className="overline text-[9px]">AI</span>
          {signal.ai_grades.map((g) => (
            <span key={g.provider} className="chip chip-green" title={g.note}>
              {g.provider.toUpperCase()} {g.score}/10
            </span>
          ))}
        </div>
      )}

      {/* AI reasoning */}
      {signal.ai_reasoning && (
        <div className="mt-3 pt-3 border-t border-white/5">
          <div className="flex items-start gap-2">
            <Sparkles size={12} strokeWidth={2} className="text-brand-blue mt-1 shrink-0" />
            <p className="text-[13px] text-slate-200 leading-relaxed line-clamp-3">
              {signal.ai_reasoning}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
