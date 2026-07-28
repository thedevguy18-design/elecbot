import React, { useEffect, useState } from "react";
import { Clock, Radio } from "lucide-react";
import { fetchKillZone } from "../lib/api";

/**
 * Displays the three ICT trading sessions (Asian / London / New York) as a
 * timeline with the currently-active one highlighted.  Refreshes every 60s.
 */
export default function KillZoneCard() {
  const [kz, setKz] = useState(null);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const d = await fetchKillZone();
        if (alive) setKz(d);
      } catch (e) { /* ignore */ }
    };
    load();
    const id = setInterval(load, 60000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  return (
    <div className="surface rounded-sm p-4" data-testid="kill-zone-card">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Radio size={14} strokeWidth={1.5} className="text-slate-500" />
          <span className="overline">Kill Zone · UTC {kz?.utc_hour ?? "-"}</span>
        </div>
        {kz?.is_active && (
          <span className="flex items-center gap-1.5 text-[11px] text-brand-green font-mono-num">
            <span className="live-dot" /> LIVE
          </span>
        )}
      </div>

      <div className="flex flex-col gap-2">
        {(kz?.sessions || []).map((s) => (
          <div
            key={s.name}
            className={`flex items-center justify-between rounded-sm px-3 py-2 transition-colors duration-200 border ${
              s.active
                ? "border-brand-green/40 bg-brand-green/5"
                : "border-border bg-transparent hover:bg-[#1a1d24]"
            }`}
            data-testid={`session-${s.name.toLowerCase().replace(" ", "-")}`}
          >
            <div className="flex items-center gap-2">
              <Clock size={12} strokeWidth={1.5} className={s.active ? "text-brand-green" : "text-slate-500"} />
              <span className={`font-display font-semibold text-sm ${s.active ? "text-white" : "text-slate-300"}`}>
                {s.name}
              </span>
            </div>
            <div className="font-mono-num text-xs text-slate-400">
              {String(s.start).padStart(2, "0")}:00 – {String(s.end).padStart(2, "0")}:00
            </div>
          </div>
        ))}
      </div>

      {!kz?.is_active && kz?.next_zone && (
        <p className="mt-3 text-xs text-slate-500">
          Next high-liquidity session: <span className="text-slate-300 font-medium">{kz.next_zone}</span>
        </p>
      )}
    </div>
  );
}
