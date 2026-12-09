import type { ReactNode } from "react";
import { EmptyState } from "./EmptyState";
import { ErrorState } from "./ErrorState";
import { Skeleton } from "./Skeleton";

export interface Column<T> { header: string; cell: (row: T) => ReactNode; className?: string }

interface Props<T> {
  columns: Column<T>[]; rows: T[] | undefined; rowKey: (r: T) => string | number; loading?: boolean; error?: string | null; onRetry?: () => void;
  empty?: { title: string; text?: string; action?: ReactNode }; onRowClick?: (r: T) => void;
}

/** Desktop: table. Mobile: each row becomes a compact stacked card. */
export function DataTable<T>({ columns, rows, rowKey, loading, error, onRetry, empty, onRowClick }: Props<T>) {
  if (error) return <ErrorState message={error} onRetry={onRetry} />;
  if (loading) return <div className="space-y-3 p-3">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-10" />)}</div>;
  if (!rows?.length) return <EmptyState title={empty?.title ?? "Nothing here yet"} text={empty?.text} action={empty?.action} />;
  return (
    <>
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full">
          <thead><tr className="border-b border-slate-100">{columns.map((c) => <th key={c.header} className="th">{c.header}</th>)}</tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={rowKey(r)} onClick={onRowClick ? () => onRowClick(r) : undefined} className={`border-b border-slate-50 last:border-0 ${onRowClick ? "cursor-pointer hover:bg-brand-mist" : ""}`}>
                {columns.map((c) => <td key={c.header} className={`td ${c.className ?? ""}`}>{c.cell(r)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="divide-y divide-slate-100 md:hidden">
        {rows.map((r) => (
          <li key={rowKey(r)} onClick={onRowClick ? () => onRowClick(r) : undefined} className="space-y-1 px-3 py-3">
            {columns.map((c) => <div key={c.header} className="flex justify-between gap-3 text-sm"><span className="text-ink-faint">{c.header}</span><span className="text-right">{c.cell(r)}</span></div>)}
          </li>
        ))}
      </ul>
    </>
  );
}

export function Pager({ page, total, pageSize, onPage }: { page: number; total: number; pageSize: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="flex items-center justify-between px-3 py-3 text-xs text-ink-faint">
      <span>Showing {Math.min(pageSize, Math.max(0, total - (page - 1) * pageSize))} of {total.toLocaleString()} entries</span>
      <div className="flex items-center gap-1">
        <button className="rounded-lg px-2 py-1 hover:bg-slate-100 disabled:opacity-40" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page">‹</button>
        <span className="rounded-full bg-ink px-2.5 py-1 text-white">{page}</span>
        <span>of {pages}</span>
        <button className="rounded-lg px-2 py-1 hover:bg-slate-100 disabled:opacity-40" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page">›</button>
      </div>
    </div>
  );
}
