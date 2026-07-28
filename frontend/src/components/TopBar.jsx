import React from "react";
import { Gem, LineChart, Menu, RefreshCw, Sparkles, Zap } from "lucide-react";

export default function TopBar({ onScan, scanning, strategy = "ICT", onMobileMenu }) {
  const isPremium = strategy === "PREMIUM";
  const isAstro = strategy === "ASTRO";
  const pillClass = isPremium ? "pill pill-gold" : isAstro ? "pill pill-blue" : "pill pill-green";
  const label = scanning
    ? (isPremium ? "Grading…" : isAstro ? "Aligning…" : "Scanning…")
    : (isPremium ? "Run Premium" : isAstro ? "Run Cosmic" : "Scan Now");
  const Icon = isPremium ? Gem : isAstro ? Sparkles : RefreshCw;
  const spin = scanning && !isPremium;

  return (
    <header className="sticky top-0 z-30 glass safe-bottom" style={{ borderRadius: 0 }}>
      <div className="px-4 md:px-6 h-14 flex items-center justify-between max-w-[1600px] mx-auto">
        <div className="flex items-center gap-3 min-w-0">
          {onMobileMenu && (
            <button
              onClick={onMobileMenu}
              className="md:hidden w-9 h-9 rounded-full flex items-center justify-center bg-white/5 hover:bg-white/10 transition-colors duration-200"
              data-testid="btn-mobile-menu"
              aria-label="Menu"
            >
              <Menu size={18} strokeWidth={2} className="text-white" />
            </button>
          )}
          <div className="w-9 h-9 rounded-2xl flex items-center justify-center"
               style={{
                 background: "linear-gradient(180deg, #14E37A, #00B85F)",
                 boxShadow: "4px 6px 14px rgba(0,0,0,0.35), inset 1px 1px 0 rgba(255,255,255,0.18), inset -1px -1px 0 rgba(0,0,0,0.35)",
               }}>
            <LineChart size={17} strokeWidth={2.25} className="text-black" />
          </div>
          <div className="leading-tight min-w-0">
            <div className="font-display font-black text-[15px] tracking-tight text-white truncate">
              ICT · SIGNALS
            </div>
            <div className="overline text-[9px] mt-0.5 hidden sm:block">Institutional Crypto Terminal</div>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden md:flex items-center gap-2 text-xs text-slate-400 font-mono-num">
            <span className="live-dot" /> LIVE · Binance
          </div>
          <button
            className={pillClass}
            onClick={onScan}
            disabled={scanning}
            data-testid="btn-scan-now"
          >
            <Icon size={13} strokeWidth={2.25} className={spin ? "animate-spin" : scanning ? "animate-pulse" : ""} />
            <span className="hidden sm:inline">{label}</span>
            <span className="sm:hidden">{scanning ? "…" : "Scan"}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
