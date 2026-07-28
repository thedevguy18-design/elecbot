import React from "react";
import { Activity, Award, TrendingUp, Zap } from "lucide-react";

const Stat = ({ label, value, sub, icon: Icon, tone = "white", testid, gradient }) => (
  <div className="clay p-4 sm:p-5 flex flex-col gap-1 transition-transform duration-200 hover:-translate-y-0.5" data-testid={testid}>
    <div className="flex items-center justify-between">
      <span className="overline">{label}</span>
      {Icon && (
        <div
          className="w-8 h-8 rounded-2xl flex items-center justify-center shrink-0"
          style={{
            background: gradient || "linear-gradient(180deg, rgba(255,255,255,0.06), rgba(255,255,255,0.02))",
            boxShadow: "inset 1px 1px 0 rgba(255,255,255,0.06), 2px 2px 8px rgba(0,0,0,0.35)",
          }}
        >
          <Icon size={14} strokeWidth={2} className="text-white/70" />
        </div>
      )}
    </div>
    <div className={`font-display font-black text-3xl sm:text-[34px] font-mono-num leading-none mt-1 ${
      tone === "green" ? "text-brand-green" : tone === "red" ? "text-brand-red" : "text-white"
    }`}>
      {value}
    </div>
    {sub && <span className="text-[11px] text-slate-400 font-mono-num mt-1">{sub}</span>}
  </div>
);

export default function KPIStats({ stats }) {
  const s = stats || {};
  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4" data-testid="kpi-stats">
      <Stat
        label="Signals · today"
        value={s.total_today ?? "-"}
        sub={`${s.active_count ?? 0} active now`}
        icon={Zap}
        gradient="linear-gradient(180deg, rgba(78,161,255,0.30), rgba(78,161,255,0.10))"
        testid="stat-today"
      />
      <Stat
        label="Win rate · 7d"
        value={s.win_rate_7d != null ? `${s.win_rate_7d}%` : "-"}
        sub="TP1+ / (TP+SL)"
        icon={TrendingUp}
        gradient="linear-gradient(180deg, rgba(0,230,118,0.30), rgba(0,230,118,0.10))"
        tone={s.win_rate_7d >= 55 ? "green" : "white"}
        testid="stat-winrate-7d"
      />
      <Stat
        label="Win rate · 30d"
        value={s.win_rate_30d != null ? `${s.win_rate_30d}%` : "-"}
        sub="last 30 days"
        icon={Activity}
        gradient="linear-gradient(180deg, rgba(0,230,118,0.30), rgba(0,230,118,0.10))"
        tone={s.win_rate_30d >= 55 ? "green" : "white"}
        testid="stat-winrate-30d"
      />
      <Stat
        label="Best pair · 7d"
        value={s.best_pair_7d ? s.best_pair_7d.replace("USDT", "") : "—"}
        sub={s.avg_rr ? `Avg RR ${s.avg_rr}:1` : "no data"}
        icon={Award}
        gradient="linear-gradient(180deg, rgba(255,214,10,0.30), rgba(255,214,10,0.10))"
        testid="stat-bestpair"
      />
    </div>
  );
}
