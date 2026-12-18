import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { getUserDetail } from "../../api/admin";
import { errMsg } from "../../api/client";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { ErrorState } from "../../components/ui/ErrorState";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatCard } from "../../components/ui/StatCard";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { Beneficiary, Rule, Txn } from "../../types";
import { fmtDate, fmtDateTime, ordinal } from "../../utils/date";
import { formatNaira, formatSigned, ruleValueLabel } from "../../utils/money";
import { WalletCard } from "../wallets/WalletCard";
import { SplitRunDetail } from "../splits/SplitRunDetail";
import { PayInModal } from "./PayInModal";

const TABS = ["Transactions", "Split", "Wallets", "Beneficiary", "Profile & Verification"] as const;

export default function UserDetailPage() {
  const id = Number(useParams().id);
  const q = useQuery({ queryKey: ["admin-user", id], queryFn: () => getUserDetail(id), refetchInterval: 15000 });
  const [tab, setTab] = useState<(typeof TABS)[number]>("Transactions");
  const [pay, setPay] = useState(false);
  const [openRun, setOpenRun] = useState<number | null>(null);
  if (q.isLoading) return <div className="space-y-3 py-10"><Skeleton className="h-24" /><Skeleton className="h-64" /></div>;
  if (q.isError || !q.data) return <ErrorState message={errMsg(q.error)} onRetry={() => q.refetch()} />;
  const d = q.data, u = d.user;
  const tx: Column<Txn>[] = [
    { header: "Reference", cell: (t) => <span className="font-mono text-xs">{t.reference}</span> }, { header: "Destination", cell: (t) => t.description },
    { header: "Category", cell: (t) => (t.category ? <span className="chip">{t.category}</span> : "-") }, { header: "Date", cell: (t) => <span className="text-xs">{fmtDateTime(t.created_at)}</span> },
    { header: "Status", cell: (t) => <StatusBadge status={t.status} /> }, { header: "Amount", cell: (t) => formatSigned(t.signed_amount), className: "text-right" },
    { header: "Payout Authorization", cell: (t) => t.type === "beneficiary_transfer" && t.status === "pending" ? <span className="text-xs text-ink-faint">{t.provider_status ?? "Waiting for provider"}</span> : "-" },
  ];
  const rc: Column<Rule>[] = [
    { header: "Rule Name", cell: (r) => r.name }, { header: "Destination", cell: (r) => r.destination }, { header: "Method", cell: (r) => ruleValueLabel(r.method, r.value) },
    { header: "Priority", cell: (r) => r.priority }, { header: "Status", cell: (r) => <StatusBadge status={r.status} /> }, { header: "Date Created", cell: (r) => fmtDate(r.created_at) },
  ];
  const bc: Column<Beneficiary>[] = [
    { header: "Recipient / Entity", cell: (b) => b.name }, { header: "Bank Name", cell: (b) => b.bank_name }, { header: "Account Number", cell: (b) => b.account_number },
    { header: "Category", cell: (b) => <span className="chip">{b.category}</span> }, { header: "Rule", cell: (b) => (b.rule ? ruleValueLabel(b.rule.method, b.rule.value) : "-") },
  ];
  return (
    <>
      <PageHeader title="Users" crumbs={[{ label: "Dashboard", to: "/admin" }, { label: "Manage Users", to: "/admin/users" }, { label: u.name }]} />
      <div className="card mb-4 flex flex-wrap items-center justify-between gap-3 p-4"><div className="flex items-center gap-3"><span className="grid h-14 w-14 place-items-center rounded-full bg-ink text-lg text-white">{u.name[0]}</span><div><p className="text-lg font-semibold">{u.name} <StatusBadge status={u.kyc_status === "approved" ? "verified" : u.kyc_status} /></p><p className="text-xs text-ink-faint">{u.email} · Country: {u.country ?? "-"} · Joined: {fmtDate(u.joined)}</p></div></div>
        <Button disabled={!u.payin_eligible} title={u.payin_blocked_reason ?? undefined} onClick={() => setPay(true)}>Pay salary</Button></div>
      <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard title="Active Wallet" value={d.counts.wallets} sub={`Cumulative balance: ${formatNaira(d.counts.wallet_balance)}`} /><StatCard title="Saved Beneficiaries" value={d.counts.beneficiaries} />
        <StatCard title="Active Split Rule" value={d.counts.active_rules} /><StatCard title="Expected Salary Date" value={u.payday ? `${ordinal(u.payday)} of month` : "Not set"} sub="Estimate only" />
      </div>
      <div className="card p-3">
        <div className="mb-2 inline-flex flex-wrap rounded-lg bg-slate-100 p-1 text-xs" role="tablist">{TABS.map((t) => <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className={`rounded-md px-3 py-1 ${tab === t ? "bg-white shadow" : ""}`}>{t}</button>)}</div>
        {tab === "Transactions" && <>
          <h3 className="p-2 font-semibold">Customer Transactions</h3>
          <DataTable columns={tx} rows={d.transactions} rowKey={(t) => t.id} empty={{ title: "No financial activity yet" }} />
          <div className="mt-6 border-t border-slate-200 pt-4">
            <h3 className="px-2 font-semibold">Internal Accounting — Settlements</h3>
            <p className="px-2 pb-2 text-xs text-ink-faint">
              Internal ledger movements only. These are not additional customer debits.
            </p>
            <DataTable
              columns={[
                { header: "Reference", cell: (t: Txn) => <span className="font-mono text-xs">{t.reference}</span> },
                { header: "Description", cell: (t: Txn) => t.description },
                { header: "Date", cell: (t: Txn) => <span className="text-xs">{fmtDateTime(t.created_at)}</span> },
                { header: "Status", cell: (t: Txn) => <StatusBadge status={t.status} /> },
                { header: "Settlement Amount", cell: (t: Txn) => formatNaira(t.amount), className: "text-right" },
              ]}
              rows={d.internal_transactions}
              rowKey={(t) => t.id}
              empty={{ title: "No internal settlements" }}
            />
          </div>
        </>}
        {tab === "Split" && <><h3 className="p-2 font-semibold">Split rules</h3><DataTable columns={rc} rows={d.rules} rowKey={(r) => r.id} empty={{ title: "No split rules" }} />
          <h3 className="p-2 pt-4 font-semibold">Executions</h3>
          {d.runs.length ? <ul className="divide-y divide-slate-100">{d.runs.map((r) => <li key={r.id}><button className="flex w-full items-center justify-between px-3 py-2 text-left text-sm" onClick={() => setOpenRun(openRun === r.id ? null : r.id)}><span>{r.reference} · {fmtDateTime(r.created_at)} · {formatNaira(r.salary_amount)}</span><StatusBadge status={r.status} /></button>{openRun === r.id && <SplitRunDetail id={r.id} />}</li>)}</ul> : <p className="px-3 pb-3 text-sm text-ink-soft">No executions yet.</p>}</>}
        {tab === "Wallets" && (d.wallets.length ? <div className="grid gap-3 p-2 md:grid-cols-3">{d.wallets.map((w) => <WalletCard key={w.id} w={w} />)}</div> : <p className="p-4 text-sm text-ink-soft">No wallets.</p>)}
        {tab === "Beneficiary" && <DataTable columns={bc} rows={d.beneficiaries} rowKey={(b) => b.id} empty={{ title: "No beneficiaries" }} />}
        {tab === "Profile & Verification" && (
          <div className="grid gap-4 p-2 md:grid-cols-2">
            <div className="rounded-xl border border-slate-200 p-3 text-sm"><h3 className="mb-2 font-semibold">Account Details</h3>{u.salary_account?.account_number ? <><p className="font-display text-2xl font-semibold">{u.salary_account.account_number}</p><p className="text-xs text-ink-faint">{u.salary_account.account_name} · {u.salary_account.bank_name}</p></> : <p className="text-ink-soft">No salary account yet.</p>}
              <h3 className="mb-1 mt-4 font-semibold">Other Details</h3><p className="text-xs text-ink-faint">Phone Number</p><p>{u.phone_masked ?? "-"}</p></div>
            <div className="rounded-xl border border-slate-200 p-3 text-sm"><h3 className="mb-2 font-semibold">KYC Verification Checklist</h3>{d.kyc.length ? d.kyc.map((k) => <div key={k.check} className="mb-2 flex items-center justify-between rounded-lg border border-slate-100 p-2"><span>{k.check}{k.id_masked && <span className="ml-2 text-xs text-ink-faint">{k.id_masked}</span>}</span><StatusBadge status={k.status === "failed" ? "failed" : k.status === "approved" || k.status === "verified" ? "approved" : k.status} /></div>) : <p className="text-ink-soft">No verification submitted.</p>}</div>
          </div>)}
      </div>
      {pay && <PayInModal user={u} onClose={() => setPay(false)} />}
    </>
  );
}
