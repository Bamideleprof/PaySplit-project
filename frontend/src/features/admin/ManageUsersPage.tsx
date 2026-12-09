import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { listUsers } from "../../api/admin";
import { errMsg } from "../../api/client";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { StatCard } from "../../components/ui/StatCard";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { AdminUserRow } from "../../types";
import { fmtDate, ordinal } from "../../utils/date";
import { formatNaira } from "../../utils/money";
import { PayInModal } from "./PayInModal";

export default function ManageUsersPage() {
  const [q, setQ] = useState("");
  const [kyc, setKyc] = useState("");
  const [pay, setPay] = useState<AdminUserRow | null>(null);
  const nav = useNavigate();
  const users = useQuery({ queryKey: ["admin-users", q, kyc], queryFn: () => listUsers(q || undefined, kyc || undefined) });
  const all = useQuery({ queryKey: ["admin-users", "", ""], queryFn: () => listUsers() });
  const total = all.data?.length ?? 0, verified = all.data?.filter((u) => u.kyc_status === "approved").length ?? 0;
  const cols: Column<AdminUserRow>[] = [
    { header: "Employee", cell: (u) => <><b>{u.name}</b><br /><span className="text-xs text-ink-faint">{u.email}</span></> },
    { header: "Country", cell: (u) => u.country ?? "-" }, { header: "Date Joined", cell: (u) => <span className="text-xs">{fmtDate(u.joined)}</span> },
    { header: "KYC Verification", cell: (u) => <StatusBadge status={u.kyc_status === "approved" ? "verified" : u.kyc_status} /> },
    { header: "Salary Account", cell: (u) => u.salary_account?.account_number ? <>{u.salary_account.bank_name}<br /><span className="text-xs text-ink-faint">******{u.salary_account.account_number.slice(-4)}</span></> : "-" },
    { header: "Total Amount paid", cell: (u) => formatNaira(u.total_paid) }, { header: "Pay date", cell: (u) => (u.payday ? ordinal(u.payday) : "-") },
    { header: "Salary Amount", cell: (u) => (u.expected_salary ? formatNaira(u.expected_salary) : "-") },
    { header: "Action", cell: (u) => (
      <span className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
        <Button className="!px-3 !py-1 !text-xs" disabled={!u.payin_eligible} title={u.payin_blocked_reason ?? undefined} onClick={() => setPay(u)}>Pay salary</Button>
        {!u.payin_eligible && <span className="max-w-24 text-[11px] text-ink-faint">{u.payin_blocked_reason}</span>}
        <button aria-label={`View ${u.name}`} onClick={() => nav(`/admin/users/${u.id}`)}>👁</button></span>) },
  ];
  return (
    <>
      <PageHeader title="Users" crumbs={[{ label: "Dashboard", to: "/admin" }, { label: "Manage Users" }]} />
      <div className="mb-4 grid gap-3 sm:grid-cols-3"><StatCard title="Total Users" value={total} sub="Enrolled Employees" /><StatCard title="Verified Users" value={verified} sub={`${total ? Math.round((verified * 100) / total) : 0}% verification rate`} /><StatCard title="Unverified" value={total - verified} sub="Not yet approved" /></div>
      <div className="card p-3">
        <div className="flex flex-wrap items-center justify-between gap-2 p-2"><h2 className="font-semibold">All Employee</h2>
          <div className="flex items-center gap-2"><input className="field !w-48 !py-1.5" aria-label="Search users" placeholder="Search name or email" value={q} onChange={(e) => setQ(e.target.value)} />
            <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs">{[["", "All"], ["verified", "Verified"], ["unverified", "Unverified"]].map(([k, l]) => <button key={k} onClick={() => setKyc(k)} className={`rounded-md px-3 py-1 ${kyc === k ? "bg-white shadow" : ""}`}>{l}</button>)}</div></div></div>
        <DataTable columns={cols} rows={users.data} rowKey={(u) => u.id} loading={users.isLoading} error={users.isError ? errMsg(users.error) : null} onRetry={() => users.refetch()} empty={{ title: "No users found" }} onRowClick={(u) => nav(`/admin/users/${u.id}`)} />
      </div>
      {pay && <PayInModal user={pay} onClose={() => setPay(null)} />}
    </>
  );
}
