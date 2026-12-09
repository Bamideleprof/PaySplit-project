const tone: Record<string, string> = {
  successful: "bg-emerald-50 text-emerald-700", approved: "bg-emerald-50 text-emerald-700", active: "bg-emerald-50 text-emerald-700", verified: "bg-emerald-50 text-emerald-700",
  pending: "bg-amber-50 text-amber-700", pending_review: "bg-amber-50 text-amber-700", draft: "bg-slate-100 text-slate-600", paused: "bg-slate-100 text-slate-600",
  failed: "bg-red-50 text-red-700", rejected: "bg-red-50 text-red-700", reversed: "bg-red-50 text-red-700", skipped: "bg-slate-100 text-slate-600",
  partially_completed: "bg-amber-50 text-amber-700", action_required: "bg-amber-50 text-amber-700", in_progress: "bg-sky-50 text-sky-700", not_started: "bg-slate-100 text-slate-600",
};
const label = (s: string) => s.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

export function StatusBadge({ status }: { status: string }) {
  return <span className={`inline-flex rounded-md px-2 py-0.5 text-xs font-medium ${tone[status] ?? "bg-slate-100 text-slate-600"}`}>{label(status)}</span>;
}
