import type { ReactNode } from "react";

export function StatCard({ title, value, sub, onClick }: { title: string; value: ReactNode; sub?: ReactNode; onClick?: () => void }) {
  return (
    <div onClick={onClick} className={`rounded-2xl bg-gradient-to-b from-brand-soft to-white p-4 ring-1 ring-slate-200/60 ${onClick ? "cursor-pointer" : ""}`}>
      <p className="text-xs font-medium text-ink-soft">{title}</p>
      <p className="mt-2 font-display text-2xl font-semibold">{value}</p>
      {sub && <div className="mt-1 text-xs text-ink-faint">{sub}</div>}
    </div>
  );
}
