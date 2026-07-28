import React, { useCallback, useEffect, useMemo, useState } from "react";
import { toast, Toaster } from "sonner";
import { Gem, History as HistoryIcon, Info, LineChart as LineChartIcon, Radar, Sparkles, X, Zap } from "lucide-react";

import TopBar from "../components/TopBar";
import PriceTicker from "../components/PriceTicker";
import KPIStats from "../components/KPIStats";
import KillZoneCard from "../components/KillZoneCard";
import SignalCard from "../components/SignalCard";
import SignalDetail from "../components/SignalDetail";
import FilterBar from "../components/FilterBar";
import TelegramCard from "../components/TelegramCard";
import CosmicPanel from "../components/CosmicPanel";
import HistoryPanel from "../components/HistoryPanel";
import SegmentedControl from "../components/SegmentedControl";

import { fetchSignals, fetchStats, scanAstro, scanNow, scanPremium, sendDailyReport } from "../lib/api";

const DEFAULT_FILTERS = { direction: "ALL", trade_type: "ALL", status: "ACTIVE", min_confidence: "0" };

export default function Dashboard() {
  const [signals, setSignals] = useState([]);
  const [stats, setStats] = useState(null);
  const [strategy, setStrategy] = useState("ICT");
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [detail, setDetail] = useState(null);
  const [scanning, setScanning] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const params = useMemo(() => {
    const p = { strategy };
    if (filters.status !== "ALL") p.status = filters.status;
    if (filters.direction !== "ALL") p.direction = filters.direction;
    if (filters.trade_type !== "ALL") p.trade_type = filters.trade_type;
    if (filters.min_confidence !== "0") p.min_confidence = filters.min_confidence;
    return p;
  }, [filters, strategy]);

  const load = useCallback(async () => {
    try {
      const [sigs, st] = await Promise.all([fetchSignals(params), fetchStats()]);
      setSignals(sigs);
      setStats(st);
    } catch (e) { toast.error("Failed to load signals"); }
  }, [params]);

  useEffect(() => {
    load();
    const id = setInterval(load, 20000);
    return () => clearInterval(id);
  }, [load]);

  const onScan = async () => {
    if (scanning) return;
    setScanning(true);
    const label = strategy === "PREMIUM" ? "SMC Elite + Dual-AI" : strategy === "ASTRO" ? "Cosmic + Alpha" : "ICT engine";
    toast(`Scanning market with ${label}…`, {
      icon: strategy === "PREMIUM" ? <Gem size={16} className="text-brand-yellow" />
           : strategy === "ASTRO" ? <Sparkles size={16} className="text-brand-blue" />
           : <Radar size={16} className="text-brand-blue" />,
    });
    try {
      const r = strategy === "PREMIUM" ? await scanPremium()
              : strategy === "ASTRO" ? await scanAstro()
              : await scanNow();
      if (r.generated > 0) {
        toast.success(`${r.generated} new ${strategy.toLowerCase()} signal${r.generated > 1 ? "s" : ""}`, {
          description: r.signals.map((s) => `${s.symbol} ${s.direction}`).join(" · "),
        });
      } else {
        toast(`No new ${strategy.toLowerCase()} setups this scan`);
      }
      await load();
    } catch (e) { toast.error("Scan failed", { description: String(e?.message || e) }); }
    finally { setScanning(false); }
  };

  const onSendReport = async () => {
    try {
      const r = await sendDailyReport();
      toast.success(`Daily report sent to ${r.sent} subscriber(s)`);
    } catch { toast.error("Send report failed"); }
  };

  const activeCount = stats
    ? (strategy === "PREMIUM" ? stats.premium_active : strategy === "ASTRO" ? stats.astro_active : stats.ict_active)
    : 0;

  const tabOptions = [
    { value: "ICT", label: "ICT", tint: "green", count: stats?.ict_active ?? 0,
      icon: <Zap size={12} strokeWidth={2.5} />, testid: "tab-ict" },
    { value: "PREMIUM", label: "Premium", tint: "gold", count: stats?.premium_active ?? 0,
      icon: <Gem size={12} strokeWidth={2.5} />, testid: "tab-premium" },
    { value: "ASTRO", label: "Cosmic", tint: "violet", count: stats?.astro_active ?? 0,
      icon: <Sparkles size={12} strokeWidth={2.5} />, testid: "tab-astro" },
  ];

  const sidebar = (
    <div className="flex flex-col gap-4">
      <TelegramCard />
      <KillZoneCard />
      <div className="clay p-4">
        <div className="overline mb-2">
          {strategy === "PREMIUM" ? "Premium bar" : strategy === "ASTRO" ? "Cosmic notes" : "How to read signals"}
        </div>
        {strategy === "PREMIUM" ? (
          <ul className="text-[12px] text-slate-300 space-y-2 leading-relaxed">
            <li className="flex gap-2"><span className="text-brand-yellow mt-0.5">•</span> 4H bias must match 1H structure</li>
            <li className="flex gap-2"><span className="text-brand-yellow mt-0.5">•</span> Entry in the correct Premium/Discount zone</li>
            <li className="flex gap-2"><span className="text-brand-yellow mt-0.5">•</span> Displacement candle &gt; 1.2× ATR</li>
            <li className="flex gap-2"><span className="text-brand-yellow mt-0.5">•</span> <span className="text-white">Claude</span> + <span className="text-white">GPT-5.2</span> both ≥ 7/10</li>
          </ul>
        ) : strategy === "ASTRO" ? (
          <ul className="text-[12px] text-slate-300 space-y-2 leading-relaxed">
            <li className="flex gap-2"><span className="text-brand-blue mt-0.5">•</span> Mid-cap ETH/SOL ecosystem alts only</li>
            <li className="flex gap-2"><span className="text-brand-blue mt-0.5">•</span> 1h &amp; 4h chart entries · longer holds</li>
            <li className="flex gap-2"><span className="text-brand-blue mt-0.5">•</span> TP3 widened to 6R (Zaka playbook)</li>
            <li className="flex gap-2"><span className="text-brand-blue mt-0.5">•</span> Mercury retrograde ⇒ auto-trim confidence</li>
            <li className="flex gap-2"><span className="text-brand-yellow mt-0.5">•</span> Experimental · entertainment layer</li>
          </ul>
        ) : (
          <ul className="text-[12px] text-slate-300 space-y-2 leading-relaxed">
            <li className="flex gap-2"><span className="text-brand-green mt-0.5">•</span> Enter on limit at printed price</li>
            <li className="flex gap-2"><span className="text-brand-green mt-0.5">•</span> Move SL to BE after TP1 (auto-nudge in Telegram)</li>
            <li className="flex gap-2"><span className="text-brand-green mt-0.5">•</span> Invalidates on candle close beyond SL</li>
            <li className="flex gap-2"><span className="text-brand-green mt-0.5">•</span> Daily recap pushed at 22:30 PKT</li>
          </ul>
        )}
        <div className="mt-3 pt-3 border-t border-white/5 text-[11px] text-slate-500 flex items-start gap-1.5">
          <Info size={12} strokeWidth={1.5} className="mt-0.5 shrink-0" />
          <span>Educational tool · Not financial advice · Use isolated margin.</span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="App">
      <Toaster
        theme="dark"
        position="bottom-right"
        toastOptions={{
          style: {
            background: "#171D26", border: "1px solid rgba(255,255,255,0.06)", color: "#fff",
            borderRadius: "14px", fontFamily: "JetBrains Mono, monospace", fontSize: "12px",
            boxShadow: "12px 16px 40px rgba(0,0,0,0.5)",
          },
        }}
      />

      <TopBar
        onScan={onScan}
        scanning={scanning}
        strategy={strategy}
        onMobileMenu={() => setSidebarOpen(true)}
      />
      <PriceTicker />

      <main className="px-4 sm:px-6 py-6 max-w-[1600px] mx-auto">
        {/* Hero */}
        <section className="mb-6 flex items-end justify-between gap-4 flex-wrap">
          <div className="min-w-0">
            <h1 className="font-display font-black tracking-tight text-white text-3xl sm:text-5xl lg:text-6xl leading-[1.05]">
              Trade the <span
                style={{
                  background: "linear-gradient(90deg, #00E676, #4EA1FF)",
                  WebkitBackgroundClip: "text",
                  WebkitTextFillColor: "transparent",
                }}
              >algorithm</span>,<br className="hidden sm:block" /> not the emotion.
            </h1>
            <p className="mt-3 text-slate-400 text-sm max-w-2xl leading-relaxed">
              Three strategies · Telegram alerts · Daily 22:30 PKT recap · Live candlestick view.
              Switch between <span className="text-brand-green">ICT</span>, <span className="text-brand-yellow">Premium</span> and <span className="text-brand-blue">Cosmic</span> below.
            </p>
          </div>
          <div className="clay px-5 py-4 text-right shrink-0">
            <div className="overline">Active · {strategy}</div>
            <div className="font-display font-black text-white text-3xl font-mono-num mt-1">
              {activeCount} <span className="text-slate-500 text-sm">signals</span>
            </div>
          </div>
        </section>

        <section className="mb-6"><KPIStats stats={stats} /></section>

        {/* Segmented tabs + action pills */}
        <section className="mb-4 flex items-center gap-3 flex-wrap">
          <SegmentedControl value={strategy} onChange={setStrategy} options={tabOptions} />
          <div className="flex-1" />
          <button
            className={`pill ${showHistory ? "pill-blue" : "pill-ghost"}`}
            onClick={() => setShowHistory((v) => !v)}
            data-testid="btn-history"
          >
            <HistoryIcon size={12} strokeWidth={2.25} />
            <span className="hidden sm:inline">{showHistory ? "Hide" : "Show"} Backtest</span>
            <span className="sm:hidden">History</span>
          </button>
          <button className="pill pill-ghost" onClick={onSendReport} data-testid="btn-send-report">
            <LineChartIcon size={12} strokeWidth={2.25} />
            <span className="hidden sm:inline">Send Daily Report</span>
            <span className="sm:hidden">Report</span>
          </button>
        </section>

        {strategy === "ASTRO" && <section className="mb-4"><CosmicPanel /></section>}
        {showHistory && <section className="mb-4"><HistoryPanel strategy={strategy} /></section>}

        {/* Two-col grid */}
        <section className="grid grid-cols-12 gap-4 lg:gap-5">
          <aside className="hidden lg:block col-span-12 lg:col-span-3">{sidebar}</aside>

          <div className="col-span-12 lg:col-span-9">
            <div className="mb-3"><FilterBar filters={filters} setFilters={setFilters} /></div>

            {signals.length === 0 && (
              <div className="clay p-12 text-center" data-testid="empty-state">
                <div className="w-16 h-16 rounded-3xl mx-auto mb-4 flex items-center justify-center"
                     style={{ background: "linear-gradient(180deg, rgba(78,161,255,0.20), rgba(78,161,255,0.05))" }}>
                  {strategy === "PREMIUM" ? <Gem size={26} strokeWidth={1.5} className="text-brand-yellow" />
                    : strategy === "ASTRO" ? <Sparkles size={26} strokeWidth={1.5} className="text-brand-blue" />
                      : <Radar size={26} strokeWidth={1.5} className="text-brand-blue" />}
                </div>
                <h3 className="font-display font-bold text-white text-xl tracking-tight">
                  {strategy === "PREMIUM" ? "No premium setups pass the bar yet"
                    : strategy === "ASTRO" ? "No cosmic setups aligned right now"
                      : "No signals match your filters"}
                </h3>
                <p className="text-slate-400 text-sm mt-2 max-w-md mx-auto">
                  {strategy === "PREMIUM"
                    ? "Premium requires 4-TF alignment + Claude & GPT-5.2 both scoring 7+."
                    : strategy === "ASTRO"
                      ? "The Cosmic layer only fires when moon + numerology + market structure agree."
                      : "Try loosening confidence or switching to 'All signals'."}
                </p>
              </div>
            )}

            <div className="grid md:grid-cols-2 gap-3 sm:gap-4" data-testid="signals-feed">
              {signals.map((s, i) => (
                <div key={s.id} style={{ animationDelay: `${Math.min(i, 8) * 40}ms` }}>
                  <SignalCard signal={s} onOpen={setDetail} />
                </div>
              ))}
            </div>
          </div>
        </section>

        <footer className="mt-10 pt-6 border-t border-white/5 text-[11px] text-slate-600 flex items-center justify-between flex-wrap gap-2">
          <span className="font-mono-num">Data by Binance · Reasoning by Claude Sonnet 4.5 · Grading by Claude + GPT-5.2 · Cosmic is experimental</span>
          <span className="font-mono-num">Not financial advice · DYOR</span>
        </footer>
      </main>

      {/* Mobile sidebar drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" data-testid="mobile-sidebar">
          <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={() => setSidebarOpen(false)} />
          <div className="absolute right-0 top-0 bottom-0 w-[86%] max-w-[380px] glass p-4 overflow-y-auto rise-in safe-bottom" style={{ borderRadius: "22px 0 0 22px" }}>
            <div className="flex items-center justify-between mb-4">
              <div className="overline">Panel</div>
              <button onClick={() => setSidebarOpen(false)} className="w-9 h-9 rounded-full bg-white/5 hover:bg-white/10 flex items-center justify-center">
                <X size={16} className="text-white" />
              </button>
            </div>
            {sidebar}
          </div>
        </div>
      )}

      <SignalDetail signal={detail} open={!!detail} onOpenChange={(v) => !v && setDetail(null)} />
    </div>
  );
}
