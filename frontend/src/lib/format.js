// Number & date formatting helpers for the trading terminal.

export const fmtPrice = (n) => {
  if (n === null || n === undefined || Number.isNaN(n)) return "-";
  const abs = Math.abs(n);
  const digits = abs >= 1000 ? 2 : abs >= 1 ? 3 : abs >= 0.01 ? 5 : 7;
  return n.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
};

export const fmtPct = (n, digits = 2) => {
  if (n === null || n === undefined || Number.isNaN(n)) return "-";
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toFixed(digits)}%`;
};

export const fmtVolume = (n) => {
  if (!n) return "-";
  if (n >= 1e9) return `${(n / 1e9).toFixed(2)}B`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(2)}M`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
  return n.toFixed(0);
};

export const fmtRelTime = (iso) => {
  if (!iso) return "-";
  const t = new Date(iso).getTime();
  const s = Math.floor((Date.now() - t) / 1000);
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
};

export const pairLabel = (sym) => {
  if (!sym) return "";
  if (sym.endsWith("USDT")) return `${sym.slice(0, -4)} / USDT`;
  return sym;
};

export const statusLabel = (s) => ({
  ACTIVE: "Active",
  TP1_HIT: "TP1 Hit",
  TP2_HIT: "TP2 Hit",
  TP3_HIT: "TP3 Hit",
  SL_HIT: "SL Hit",
  EXPIRED: "Expired",
}[s] || s);

export const statusTone = (s) => {
  if (s === "ACTIVE") return "text-brand-blue";
  if (s?.startsWith("TP")) return "text-brand-green";
  if (s === "SL_HIT") return "text-brand-red";
  return "text-slate-400";
};
