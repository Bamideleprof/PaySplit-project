import { useState } from "react";
import { download } from "../../api/client";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { toast } from "../../store/toastStore";
import { TransactionsTable } from "./TransactionsTable";

const TABS = [["all", "All"], ["wallet", "Wallet"], ["beneficiary", "Beneficiary"]] as const;

export default function TransactionsPage() {
  const [group, setGroup] = useState("all");
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const exp = (format: "csv" | "pdf") => download("/statements", `paysplit-statement.${format}`, { format, ...(from && { date_from: from }), ...(to && { date_to: to }) }).catch(() => toast.err("Couldn't export the statement."));
  return (
    <>
      <PageHeader title="Transactions" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Transactions" }]}
        action={<div className="flex gap-2"><Button variant="outline" onClick={() => exp("pdf")}>Statement PDF</Button><Button onClick={() => exp("csv")}>⬆ Export Statement CSV</Button></div>} />
      <div className="card p-3">
        <div className="flex flex-wrap items-center justify-between gap-3 p-2">
          <h2 className="font-semibold">Transaction &amp; Splits History</h2>
          <div className="flex flex-wrap items-center gap-2">
            <input className="field !w-44 !py-1.5" placeholder="Search reference…" aria-label="Search" value={q} onChange={(e) => setQ(e.target.value)} />
            <select className="field !w-32 !py-1.5" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All status</option><option value="successful">Successful</option><option value="pending">Pending</option><option value="failed">Failed</option><option value="reversed">Reversed</option>
            </select>
            <input type="date" aria-label="From date" className="field !w-36 !py-1.5" value={from} onChange={(e) => setFrom(e.target.value)} />
            <input type="date" aria-label="To date" className="field !w-36 !py-1.5" value={to} onChange={(e) => setTo(e.target.value)} />
            <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs" role="tablist">
              {TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={group === k} onClick={() => setGroup(k)} className={`rounded-md px-3 py-1 ${group === k ? "bg-white shadow" : ""}`}>{l}</button>)}
            </div>
          </div>
        </div>
        <TransactionsTable key={`${group}${q}${status}${from}${to}`} pager query={{ group, q: q || undefined, status: status || undefined, date_from: from || undefined, date_to: to || undefined }} />
      </div>
    </>
  );
}
