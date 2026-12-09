import { Link } from "react-router-dom";
import type { Wallet } from "../../types";
import { formatNaira } from "../../utils/money";
import { fmtDate } from "../../utils/date";

const TINT: Record<string, string> = { green: "bg-emerald-50", orange: "bg-orange-50", purple: "bg-violet-50", blue: "bg-sky-50", black: "bg-slate-100" };
const BAR: Record<string, string> = { green: "bg-emerald-500", orange: "bg-orange-500", purple: "bg-violet-500", blue: "bg-brand", black: "bg-ink" };

export function WalletCard({ w }: { w: Wallet }) {
  return (
    <div className={`rounded-2xl p-4 ${TINT[w.accent_color] ?? TINT.blue}`}>
      <div className="flex items-start justify-between gap-3">
        <div><p className="font-semibold">{w.name}</p><p className="text-xs text-ink-soft">{w.category}</p></div>
        <p className="font-display text-xl font-semibold">{formatNaira(w.balance)}</p>
      </div>
      {w.target_amount ? (
        <div className="mt-4">
          <div className="flex justify-between text-xs text-ink-soft"><span>Target: {formatNaira(w.target_amount)}</span><span>{w.progress_pct}%</span></div>
          <div className="mt-1 h-2 overflow-hidden rounded-full bg-white/70" role="progressbar" aria-valuenow={w.progress_pct ?? 0} aria-valuemin={0} aria-valuemax={100} aria-label={`${w.name} progress`}>
            <div className={`h-full rounded-full ${BAR[w.accent_color] ?? BAR.blue}`} style={{ width: `${w.progress_pct}%` }} />
          </div>
        </div>
      ) : <p className="mt-4 text-xs text-ink-soft">No target set</p>}
      <div className="mt-3 flex items-center justify-between text-xs"><span className="text-ink-faint">Created: {fmtDate(w.created_at)}</span><Link to={`/destinations/wallets/${w.id}`} className="font-medium">View wallet →</Link></div>
    </div>
  );
}
