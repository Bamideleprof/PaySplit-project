import type { Rule } from "../../types";
import { formatNaira } from "../../utils/money";

const COLORS = ["#2fa4f5", "#22d3ee", "#0b1b2b", "#1e4f8a", "#1d3fa8", "#7dd3fc", "#475569", "#0ea5e9"];

/** Segments are each active rule's share of the salary baseline; the grey rest is what stays in the salary account. */
export function AllocationBar({ rules, baseline }: { rules: Rule[]; baseline: number }) {
  const segs = rules.filter((r) => r.status === "active").map((r, i) => ({ r, amount: r.method === "fixed" ? r.value : Math.floor((baseline * r.value) / 10000), color: COLORS[i % COLORS.length] }));
  const total = segs.reduce((s, x) => s + x.amount, 0);
  const pct = baseline ? Math.min(100, Math.round((total * 100) / baseline)) : 0;
  return (
    <div>
      <div className="flex items-center justify-between text-xs"><span className="text-ink-soft">Allocation Progress: <b className="text-ink">{pct}% of Salary</b></span><span className="text-ink-faint">{formatNaira(Math.max(0, baseline - total))} unallocated</span></div>
      <div className="mt-2 flex h-3 overflow-hidden rounded-full bg-slate-200" role="img" aria-label={`${pct}% of salary allocated`}>
        {baseline > 0 && segs.map((s) => <div key={s.r.id} title={`${s.r.name}: ${formatNaira(s.amount)}`} style={{ width: `${(s.amount * 100) / baseline}%`, background: s.color }} />)}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-soft">
        {segs.map((s) => <li key={s.r.id} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: s.color }} />{s.r.name}</li>)}
        <li className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-slate-300" />Salary account (kept)</li>
      </ul>
    </div>
  );
}
