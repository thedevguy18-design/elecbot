import React from "react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./ui/select";
import { Filter, RotateCcw } from "lucide-react";

const dirs = [
  { v: "ALL", label: "All directions" },
  { v: "LONG", label: "Long only" },
  { v: "SHORT", label: "Short only" },
];
const types = [
  { v: "ALL", label: "All trade types" },
  { v: "Scalp", label: "Scalp" },
  { v: "Intraday", label: "Intraday" },
  { v: "Swing", label: "Swing" },
];
const statuses = [
  { v: "ACTIVE", label: "Active only" },
  { v: "ALL", label: "All signals" },
  { v: "TP1_HIT", label: "TP1 hit" },
  { v: "TP2_HIT", label: "TP2 hit" },
  { v: "TP3_HIT", label: "TP3 hit" },
  { v: "SL_HIT", label: "SL hit" },
];
const confs = [
  { v: "0", label: "Any confidence" },
  { v: "55", label: "55%+" },
  { v: "65", label: "65%+" },
  { v: "75", label: "75%+" },
  { v: "85", label: "85%+" },
];

export default function FilterBar({ filters, setFilters }) {
  const set = (k) => (v) => setFilters({ ...filters, [k]: v });
  const reset = () =>
    setFilters({ direction: "ALL", trade_type: "ALL", status: "ACTIVE", min_confidence: "0" });

  const trigger =
    "bg-white/5 border border-white/5 rounded-full h-9 text-slate-200 font-mono-num text-[11px] hover:bg-white/10 transition-colors data-[placeholder]:text-slate-500 px-4";

  return (
    <div className="clay p-3 flex items-center flex-wrap gap-2" data-testid="filter-bar">
      <div className="flex items-center gap-2 pr-3 border-r border-white/5">
        <div className="w-8 h-8 rounded-2xl flex items-center justify-center bg-white/5">
          <Filter size={13} strokeWidth={2} className="text-slate-300" />
        </div>
        <span className="overline">Filters</span>
      </div>

      <div className="min-w-[140px] flex-1 sm:flex-none">
        <Select value={filters.status} onValueChange={set("status")}>
          <SelectTrigger className={trigger} data-testid="filter-status"><SelectValue /></SelectTrigger>
          <SelectContent className="clay border-white/5">
            {statuses.map((o) => <SelectItem key={o.v} value={o.v} className="font-mono-num text-xs">{o.label}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>

      <div className="min-w-[140px] flex-1 sm:flex-none">
        <Select value={filters.direction} onValueChange={set("direction")}>
          <SelectTrigger className={trigger} data-testid="filter-direction"><SelectValue /></SelectTrigger>
          <SelectContent className="clay border-white/5">
            {dirs.map((o) => <SelectItem key={o.v} value={o.v} className="font-mono-num text-xs">{o.label}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>

      <div className="min-w-[140px] flex-1 sm:flex-none">
        <Select value={filters.trade_type} onValueChange={set("trade_type")}>
          <SelectTrigger className={trigger} data-testid="filter-type"><SelectValue /></SelectTrigger>
          <SelectContent className="clay border-white/5">
            {types.map((o) => <SelectItem key={o.v} value={o.v} className="font-mono-num text-xs">{o.label}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>

      <div className="min-w-[140px] flex-1 sm:flex-none">
        <Select value={filters.min_confidence} onValueChange={set("min_confidence")}>
          <SelectTrigger className={trigger} data-testid="filter-confidence"><SelectValue /></SelectTrigger>
          <SelectContent className="clay border-white/5">
            {confs.map((o) => <SelectItem key={o.v} value={o.v} className="font-mono-num text-xs">{o.label}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>

      <button
        onClick={reset}
        className="pill pill-ghost h-9"
        data-testid="filter-reset"
      >
        <RotateCcw size={12} strokeWidth={2.25} /> Reset
      </button>
    </div>
  );
}
