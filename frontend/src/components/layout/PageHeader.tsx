import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export function PageHeader({ title, crumbs, action }: { title: string; crumbs: { label: string; to?: string }[]; action?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3 py-6">
      <div>
        <h1 className="text-2xl font-semibold">{title}</h1>
        <nav aria-label="Breadcrumb" className="mt-1 text-xs text-ink-faint">
          {crumbs.map((c, i) => (
            <span key={c.label}>{i > 0 && " / "}{c.to ? <Link to={c.to} className="text-brand hover:underline">{c.label}</Link> : c.label}</span>
          ))}
        </nav>
      </div>
      {action}
    </div>
  );
}
