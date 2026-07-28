import React, { useEffect, useState } from "react";
import { Moon, Sparkles } from "lucide-react";
import { fetchCosmic } from "../lib/api";

/**
 * Cosmic context card — shown above the ASTRO signals feed.
 * Displays real moon phase, mercury retrograde status, numerology digit and
 * a bias verdict.  Labelled explicitly as experimental / entertainment.
 */
export default function CosmicPanel() {
  const [ctx, setCtx] = useState(null);

  useEffect(() => {
    let alive = true;
    fetchCosmic().then((c) => alive && setCtx(c)).catch(() => {});
    const id = setInterval(() => fetchCosmic().then((c) => alive && setCtx(c)).catch(() => {}), 60000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  if (!ctx) return null;

  const biasTone = ctx.cosmic_bias === "BULLISH" ? "text-brand-green"
    : ctx.cosmic_bias === "BEARISH" ? "text-brand-red" : "text-slate-300";

  return (
    <div
      className="surface rounded-sm p-4 relative overflow-hidden"
      style={{ backgroundImage: "radial-gradient(ellipse 80% 60% at 100% 0%, rgba(78,161,255,0.10), transparent 60%)" }}
      data-testid="cosmic-panel"
    >
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Sparkles size={14} strokeWidth={1.75} className="text-brand-yellow" />
          <span className="overline">Cosmic Context · UTC now</span>
        </div>
        <span className={`chip ${ctx.cosmic_bias === "BULLISH" ? "chip-green" : ctx.cosmic_bias === "BEARISH" ? "chip-red" : ""}`}>
          Bias: {ctx.cosmic_bias}
        </span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Moon</div>
          <div className="flex items-center gap-2 mt-1">
            <Moon size={14} strokeWidth={1.5} className="text-slate-400" />
            <div className="font-display font-semibold text-white text-sm">{ctx.moon_phase}</div>
          </div>
          <div className="font-mono-num text-[10px] text-slate-500 mt-0.5">{ctx.moon_illumination_pct}% illuminated</div>
        </div>
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Mercury</div>
          <div className={`font-display font-semibold text-sm mt-1 ${ctx.mercury_retrograde ? "text-brand-red" : "text-brand-green"}`}>
            {ctx.mercury_retrograde ? "Retrograde" : "Direct"}
          </div>
          <div className="text-[10px] text-slate-500 mt-0.5">{ctx.mercury_retrograde ? "trim size" : "clear window"}</div>
        </div>
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Day</div>
          <div className="font-display font-semibold text-white text-sm mt-1">{ctx.day_of_month}</div>
          <div className="text-[10px] text-slate-500 mt-0.5">of the month</div>
        </div>
        <div className="surface-2 rounded-sm p-3">
          <div className="overline">Numerology</div>
          <div className={`font-display font-semibold text-sm mt-1 ${[3, 7, 9].includes(ctx.numerology_digit) ? "text-brand-yellow" : "text-white"}`}>
            {ctx.numerology_digit}
          </div>
          <div className="text-[10px] text-slate-500 mt-0.5">{[3, 7, 9].includes(ctx.numerology_digit) ? "high-energy" : "discipline"}</div>
        </div>
      </div>

      <div className="mt-3 text-[11px] text-slate-500 leading-relaxed">
        <span className="text-slate-400 font-semibold">Note:</span> financial astrology has no proven predictive power — this tab is
        <span className="text-white"> experimental / vibes</span>. The <span className="text-brand-yellow">Alpha Playbook</span> layer picks
        mid-cap ETH/SOL ecosystem alts on 1h–4h with wider TP3 (6R) — inspired by the Waqar-Zaka discretionary style.
      </div>
    </div>
  );
}
