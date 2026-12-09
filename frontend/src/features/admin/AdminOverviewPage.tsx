import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { getOverview } from "../../api/admin";
import { errMsg } from "../../api/client";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { ErrorState } from "../../components/ui/ErrorState";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatCard } from "../../components/ui/StatCard";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { greeting, fmtDate } from "../../utils/date";
import { formatNaira } from "../../utils/money";
import type { AdminUserRow, SalaryRow } from "../../types";

export default function AdminOverviewPage() {
  const q = useQuery({ queryKey: ["admin-overview"], queryFn: getOverview, refetchInterval: 15000 });
  const nav = useNavigate();
  if (q.isLoading) return <div className="space-y-4 py-8"><Skeleton className="h-12 w-72" /><div className="grid gap-3 md:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}</div></div>;
  if (q.isError || !q.data) return <ErrorState message={errMsg(q.error)} onRetry={() => q.refetch()} />;
  const d = q.data;
  const uc: Column<AdminUserRow>[] = [
    { header: "Employee", cell: (u) => <><b>{u.name}</b><br /><span className="text-xs text-ink-faint">{u.email}</span></> }, { header: "Joined", cell: (u) => fmtDate(u.joined) },
    { header: "Verification", cell: (u) => <StatusBadge status={u.kyc_status} /> }, { header: "Action", cell: (u) => <button aria-label={`View ${u.name}`} onClick={() => nav(`/admin/users/${u.id}`)}>👁</button> },
  ];
  const sc: Column<SalaryRow>[] = [
    { header: "Employee", cell: (s) => <><b>{s.employee}</b><br /><span className="text-xs text-ink-faint">{s.email}</span></> }, { header: "Pay ID", cell: (s) => <span className="font-mono text-xs">{s.reference}</span> },
    { header: "Status", cell: (s) => <StatusBadge status={s.status} /> }, { header: "Amount", cell: (s) => <span className="text-brand">{formatNaira(s.amount)}</span> },
  ];
  return (
    <div className="space-y-4 pb-10">
      <div className="py-6"><h1 className="text-3xl font-semibold">{greeting()}!</h1><p className="text-sm text-ink-soft">{new Date().toLocaleDateString("en-NG", { weekday: "long", month: "long", day: "numeric", year: "numeric" })}</p></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard title="Total Users" value={d.total_users} sub={<Link to="/admin/users" className="text-brand">Browse/view all</Link>} />
        <StatCard title="Verified Users" value={d.verified_users} sub={`${d.verification_rate}% verification rate`} />
        <StatCard title="Pending Verification" value={d.pending_verification} sub="Pending compliance ID review" />
        <StatCard title="Total Salary Paid" value={formatNaira(d.total_salary_paid)} sub={`Disbursed to ${d.paid_employees} employees`} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card p-3"><h2 className="p-2 font-semibold">Recent Users</h2><DataTable columns={uc} rows={d.recent_users} rowKey={(u) => u.id} empty={{ title: "No users yet" }} /></section>
        <section className="card p-3"><h2 className="p-2 font-semibold">Recent Salary payment</h2><DataTable columns={sc} rows={d.recent_salary} rowKey={(s) => s.id} empty={{ title: "No salary payments yet", text: "Pay-ins appear here once the provider confirms them." }} /></section>
      </div>
    </div>
  );
}
