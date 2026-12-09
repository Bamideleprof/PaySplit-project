import { useQuery } from "@tanstack/react-query";
import { Fragment, useState } from "react";
import { errMsg } from "../../api/client";
import { listRuns } from "../../api/splits";
import { PageHeader } from "../../components/layout/PageHeader";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorState } from "../../components/ui/ErrorState";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { fmtDateTime } from "../../utils/date";
import { formatNaira } from "../../utils/money";
import { SplitRunDetail } from "./SplitRunDetail";

export default function SplitHistoryPage() {
  const q = useQuery({ queryKey: ["splits"], queryFn: listRuns, refetchInterval: 15000 });
  const [open, setOpen] = useState<number | null>(null);
  return (
    <>
      <PageHeader title="Split History" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Split Rules", to: "/rules" }, { label: "History" }]} />
      <div className="card overflow-x-auto p-3">
        {q.isLoading && <Skeleton className="h-32" />}
        {q.isError && <ErrorState message={errMsg(q.error)} onRetry={() => q.refetch()} />}
        {q.data && !q.data.length && <EmptyState title="No splits yet" text="When salary arrives, each run and its breakdown will be listed here." />}
        {!!q.data?.length && (
          <table className="w-full text-left"><thead><tr className="border-b border-slate-100"><th className="th">Date</th><th className="th">Run</th><th className="th">Trigger</th><th className="th text-right">Salary</th><th className="th text-right">To wallets</th><th className="th text-right">To beneficiaries</th><th className="th text-right">Remaining</th><th className="th">Status</th></tr></thead>
            <tbody>{q.data.map((r) => (
              <Fragment key={r.id}>
                <tr className="cursor-pointer border-b border-slate-50 hover:bg-brand-mist" onClick={() => setOpen(open === r.id ? null : r.id)} aria-expanded={open === r.id}>
                  <td className="td whitespace-nowrap text-xs">{fmtDateTime(r.created_at)}</td><td className="td font-mono text-xs">{r.reference}</td><td className="td capitalize">{r.trigger}</td>
                  <td className="td text-right">{formatNaira(r.salary_amount)}</td><td className="td text-right">{formatNaira(r.to_wallets)}</td><td className="td text-right">{formatNaira(r.to_beneficiaries)}</td><td className="td text-right">{formatNaira(r.remaining)}</td><td className="td"><StatusBadge status={r.status} /></td>
                </tr>
                {open === r.id && <tr><td colSpan={8}><SplitRunDetail id={r.id} /></td></tr>}
              </Fragment>))}</tbody></table>
        )}
      </div>
    </>
  );
}
