import React, { useEffect, useMemo, useRef, useState } from "react";
import { fetchPrices } from "../lib/api";
import { fmtPrice, fmtPct, pairLabel } from "../lib/format";

/** Top-of-page live ticker: horizontal scroll of 24h price+change per pair.
 *  Refreshes every 15s and flashes the price cell on tick change.
 */
export default function PriceTicker() {
  const [prices, setPrices] = useState([]);
  const prevRef = useRef({});
  const [flashes, setFlashes] = useState({});

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const p = await fetchPrices();
        if (!alive) return;
        const nextFlash = {};
        for (const t of p) {
          const prev = prevRef.current[t.symbol];
          if (prev !== undefined && prev !== t.price) nextFlash[t.symbol] = t.price > prev ? "up" : "down";
          prevRef.current[t.symbol] = t.price;
        }
        setFlashes(nextFlash);
        setPrices(p);
        setTimeout(() => setFlashes({}), 900);
      } catch (e) { /* ignore */ }
    };
    load();
    const id = setInterval(load, 5000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const doubled = useMemo(() => [...prices, ...prices], [prices]);

  if (!prices.length) {
    return <div className="h-11 border-y border-white/5 bg-black/20 flex items-center px-6 overline">Loading market data…</div>;
  }

  return (
    <div
      className="h-11 overflow-hidden ticker-strip relative bg-black/20 backdrop-blur-md border-y border-white/5"
      data-testid="price-ticker"
    >
      <div className="ticker-track flex items-center gap-8 h-full whitespace-nowrap px-6" style={{ width: "200%" }}>
        {doubled.map((t, i) => {
          const up = t.change_24h_pct >= 0;
          const flash = flashes[t.symbol];
          return (
            <div
              key={`${t.symbol}-${i}`}
              className={`flex items-center gap-2 h-full px-2 rounded-lg ${
                flash === "up" ? "flash-green" : flash === "down" ? "flash-red" : ""
              }`}
              data-testid={i < prices.length ? `ticker-${t.symbol}` : undefined}
            >
              <span className="font-display font-bold text-[13px] text-white">
                {pairLabel(t.symbol).replace(" / USDT", "")}
              </span>
              <span className="font-mono-num text-[13px] text-slate-200">{fmtPrice(t.price)}</span>
              <span className={`font-mono-num text-[12px] font-semibold ${up ? "text-brand-green" : "text-brand-red"}`}>
                {fmtPct(t.change_24h_pct)}
              </span>
              <span className="w-px h-4 bg-white/8" />
            </div>
          );
        })}
      </div>
    </div>
  );
}
