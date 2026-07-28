import React from "react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "./ui/dialog";
import {
  AlertTriangle, ArrowDownRight, ArrowUpRight, Clock, Layers, LineChart, ShieldAlert,
  Sparkles, Target, TrendingUp, Zap,
} from "lucide-react";
import CandleChart from "./CandleChart";
import { fmtPrice, fmtPct, pairLabel, statusLabel, statusTone } from "../lib/format";

const Row = ({ label, value, tone = "text-white" }) => (
  <div className="flex items-center justify-between py-2 border-b border-border last:border-0">
    <span className="overline">{label}</span>
    <span className={`font-mono-num text-sm font-semibold ${tone}`}>{value}</span>
  </div>
);

export default function SignalDetail({ signal, open, onOpenChange }) {
  if (!signal) return null;
  const isLong = signal.direction === "LONG";
  const DirIcon = isLong ? ArrowUpRight : ArrowDownRight;
  const dirTone = isLong ? "text-brand-green" : "text-brand-red";
  const dirBg = isLong ? "bg-brand-green/10 border-brand-green/25" : "bg-brand-red/10 border-brand-red/25";

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="max-w-3xl border-0 rounded-3xl p-0 overflow-hidden max-h-[92vh] overflow-y-auto"
        style={{
          background: "linear-gradient(160deg, #1a222c 0%, #131820 100%)",
          boxShadow: "0 30px 100px rgba(0,0,0,0.7), inset 1px 1px 0 rgba(255,255,255,0.05)",
        }}
        data-testid="signal-detail-modal"
      >
        <DialogHeader className="p-5 pb-4 border-b border-white/5 pr-14">
          <DialogTitle className="flex items-center gap-3 flex-wrap">
            <div className={`w-10 h-10 rounded-sm border ${dirBg} flex items-center justify-center`}>
              <DirIcon size={20} strokeWidth={1.75} className={dirTone} />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-display font-bold text-xl tracking-tight text-white">
                  {pairLabel(signal.symbol)}
                </span>
                <span className={`font-mono-num text-sm font-semibold ${dirTone}`}>{signal.direction}</span>
                <span className="chip">{signal.trade_type}</span>
                <span className="chip">{signal.timeframe.toUpperCase()}</span>
                <span className="chip">{signal.strategy}</span>
              </div>
              <div className={`text-xs mt-1 font-mono-num ${statusTone(signal.status)}`}>
                {statusLabel(signal.status)}
                {signal.exit_price ? ` · exit ${fmtPrice(signal.exit_price)}` : ""}
              </div>
            </div>
            <div className="text-right">
              <div className="overline">Confidence</div>
              <div className={`font-mono-num text-2xl font-bold ${signal.confidence >= 80 ? "text-brand-green" : "text-brand-blue"}`}>
                {signal.confidence}%
              </div>
            </div>
          </DialogTitle>
          <DialogDescription className="sr-only">
            Full trade brief for {signal.symbol}: levels, ICT confluence, AI grades, execution hints and invalidation rules.
          </DialogDescription>
        </DialogHeader>

        {/* Live snapshot */}
        {signal.current_price != null && (
          <div className={`px-5 pt-4 ${signal.danger ? "flash-red" : ""}`}>
            <div className="surface-2 rounded-sm p-3 grid grid-cols-4 gap-3">
              <div><div className="overline text-[9px]">Live price</div><div className="font-mono-num text-white font-semibold text-sm">{fmtPrice(signal.current_price)}</div></div>
              <div><div className="overline text-[9px]">Dist to SL</div><div className={`font-mono-num font-semibold text-sm ${signal.distance_to_sl_pct < 0.3 ? "text-brand-red" : "text-slate-300"}`}>{fmtPct(signal.distance_to_sl_pct)}</div></div>
              <div><div className="overline text-[9px]">Dist to TP1</div><div className="font-mono-num text-brand-green font-semibold text-sm">{fmtPct(signal.distance_to_tp1_pct)}</div></div>
              <div><div className="overline text-[9px]">Status</div><div className={`font-mono-num font-semibold text-sm ${signal.danger ? "text-brand-red" : "text-brand-green"}`}>{signal.danger ? "⚠ Near SL" : "In play"}</div></div>
            </div>
          </div>
        )}

        {/* Candlestick chart with entry/SL/TP overlaid */}
        <div className="px-5 pt-5">
          <div className="overline mb-2 flex items-center gap-1.5"><LineChart size={11} strokeWidth={1.75} /> Live chart · levels drawn</div>
          <CandleChart signal={signal} />
        </div>

        <div className="p-5 grid md:grid-cols-2 gap-6">
          {/* Levels */}
          <div>
            <div className="overline mb-2 flex items-center gap-1.5"><Target size={11} strokeWidth={1.75} /> Trade levels</div>
            <div className="surface-2 rounded-sm px-4 py-1">
              <Row label="Entry" value={fmtPrice(signal.entry)} />
              <Row label="Stop Loss" value={fmtPrice(signal.stop_loss)} tone="text-brand-red" />
              <Row label={`TP1  (${signal.risk_reward_1}:1)`} value={fmtPrice(signal.tp1)} tone="text-brand-green" />
              <Row label={`TP2  (${signal.risk_reward_2}:1)`} value={fmtPrice(signal.tp2)} tone="text-brand-green" />
              <Row label={`TP3  (${signal.risk_reward_3}:1)`} value={fmtPrice(signal.tp3)} tone="text-brand-green" />
              <Row label="Risk" value={`${signal.risk_pct}%`} tone="text-brand-yellow" />
            </div>
          </div>

          {/* Confluence */}
          <div>
            <div className="overline mb-2 flex items-center gap-1.5"><TrendingUp size={11} strokeWidth={1.75} /> ICT confluence</div>
            <div className="surface-2 rounded-sm p-4 flex flex-col gap-3">
              {signal.concepts.map((c) => (
                <div key={c.name} className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="font-display font-semibold text-sm text-white">{c.label}</div>
                    <div className="text-xs text-slate-400 mt-0.5">{c.detail}</div>
                  </div>
                  <span className="chip shrink-0">+{c.weight}</span>
                </div>
              ))}
              {signal.session_active && signal.kill_zone && (
                <div className="text-[11px] text-brand-green font-mono-num flex items-center gap-2 mt-1">
                  <span className="live-dot" /> {signal.kill_zone} kill zone active
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Execution / futures hints */}
        <div className="px-5 pb-2">
          <div className="overline mb-2 flex items-center gap-1.5"><Zap size={11} strokeWidth={1.75} /> Execution plan · Futures</div>
          <div className="surface-2 rounded-sm p-4 grid grid-cols-2 md:grid-cols-4 gap-4">
            <div>
              <div className="overline text-[9px]">Timeframe</div>
              <div className="font-mono-num text-white text-base font-semibold flex items-center gap-1"><Layers size={12} className="text-slate-500" /> {signal.timeframe.toUpperCase()}</div>
              <div className="text-[10px] text-slate-500 mt-0.5">chart the setup was found on</div>
            </div>
            <div>
              <div className="overline text-[9px]">Expected duration</div>
              <div className="font-mono-num text-white text-base font-semibold flex items-center gap-1"><Clock size={12} className="text-slate-500" /> {signal.expected_duration}</div>
              <div className="text-[10px] text-slate-500 mt-0.5">time to hit TP1 / SL</div>
            </div>
            <div>
              <div className="overline text-[9px]">Leverage</div>
              <div className="font-mono-num text-brand-yellow text-base font-semibold">{signal.suggested_leverage}x</div>
              <div className="text-[10px] text-slate-500 mt-0.5">isolated margin</div>
            </div>
            <div>
              <div className="overline text-[9px]">Position size</div>
              <div className="font-mono-num text-white text-base font-semibold">{signal.position_size_pct}% <span className="text-slate-500 text-xs">of acct</span></div>
              <div className="text-[10px] text-slate-500 mt-0.5">risk per trade</div>
            </div>
          </div>
        </div>

        {/* AI grades */}
        {signal.ai_grades && signal.ai_grades.length > 0 && (
          <div className="px-5 pt-4">
            <div className="overline mb-2 flex items-center gap-1.5"><Sparkles size={11} strokeWidth={1.75} /> Dual-AI Consensus</div>
            <div className="surface-2 rounded-sm p-4 flex flex-col gap-3">
              {signal.ai_grades.map((g) => (
                <div key={g.provider} className="flex items-start justify-between gap-3">
                  <div>
                    <div className="font-display font-semibold text-sm text-white">
                      {g.provider === "claude" ? "Claude Sonnet 4.5" : g.provider === "gpt" ? "GPT-5.2" : g.provider}
                    </div>
                    <div className="text-xs text-slate-400 mt-0.5">{g.note || "—"}</div>
                  </div>
                  <div className="text-right">
                    <div className="font-mono-num font-bold text-lg text-brand-green">{g.score}/10</div>
                    <div className="overline text-[9px]">{g.verdict}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* AI reasoning */}
        {signal.ai_reasoning && (
          <div className="px-5 pt-4">
            <div className="overline mb-2 flex items-center gap-1.5"><Sparkles size={11} strokeWidth={1.75} /> AI · Trade Brief · Claude Sonnet 4.5</div>
            <div className="surface-2 rounded-sm p-4 text-[13px] text-slate-200 leading-relaxed" data-testid="signal-detail-reasoning">
              {signal.ai_reasoning}
            </div>
          </div>
        )}

        {/* Expert take — GPT-5.2 discretionary angle */}
        {signal.expert_take && (
          <div className="px-5 pt-4">
            <div className="overline mb-2 flex items-center gap-1.5"><Sparkles size={11} strokeWidth={1.75} /> Expert take · GPT-5.2 discretionary view</div>
            <div className="surface-2 rounded-sm p-4 text-[13px] text-slate-200 leading-relaxed" data-testid="signal-detail-expert">
              {signal.expert_take}
            </div>
          </div>
        )}

        {/* Invalidation */}
        <div className="px-5 py-5">
          <div className="overline mb-2 flex items-center gap-1.5"><ShieldAlert size={11} strokeWidth={1.75} /> Invalidation</div>
          <div className="surface-2 rounded-sm p-4 text-[13px] text-slate-300 leading-relaxed">
            {signal.invalidation}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
