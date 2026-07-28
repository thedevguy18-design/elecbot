import React from "react";

/** iOS-style segmented control. Accepts:
 *   options = [{ value, label, icon?, tint?: 'green'|'gold'|'violet'|null, count? }]
 */
export default function SegmentedControl({ value, onChange, options }) {
  return (
    <div className="segmented" data-testid="segmented-control">
      {options.map((o) => {
        const active = o.value === value;
        const tintCls = active && o.tint ? `tint-${o.tint}` : "";
        return (
          <button
            key={o.value}
            data-active={active}
            data-testid={o.testid}
            className={tintCls}
            onClick={() => onChange(o.value)}
          >
            {o.icon}
            <span className="whitespace-nowrap">{o.label}</span>
            {o.count != null && (
              <span className={`ml-1 text-[10px] font-mono-num ${active ? "text-white/70" : "text-slate-500"}`}>
                · {o.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
