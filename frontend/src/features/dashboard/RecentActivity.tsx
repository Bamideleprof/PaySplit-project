import { useState } from "react";
import { Link } from "react-router-dom";
import { TransactionsTable } from "../transactions/TransactionsTable";

export function RecentActivity() {
  const [group, setGroup] = useState("all");
  return (
    <section className="card p-3" aria-label="Recent activity">
      <div className="flex items-center justify-between p-2"><h2 className="font-semibold">Recent Activity &amp; Splits</h2>
        <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs" role="tablist">{[["all", "All Transactions"], ["wallet", "Wallets"], ["beneficiary", "Beneficiaries"]].map(([k, l]) => <button key={k} role="tab" aria-selected={group === k} onClick={() => setGroup(k)} className={`rounded-md px-3 py-1 ${group === k ? "bg-white shadow" : ""}`}>{l}</button>)}</div></div>
      <TransactionsTable key={group} query={{ group, page_size: 5 }} empty={{ title: "No activity yet", text: "Activities will be displayed here." }} />
      <div className="p-2 text-right text-xs"><Link to="/transactions" className="text-brand">View Full Ledger ›</Link></div>
    </section>
  );
}
