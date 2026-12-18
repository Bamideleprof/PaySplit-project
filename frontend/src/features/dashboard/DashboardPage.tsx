import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { listNotifications } from "../../api/notifications";
import { download, errMsg } from "../../api/client";
import { getDashboard } from "../../api/transactions";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorState } from "../../components/ui/ErrorState";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatCard } from "../../components/ui/StatCard";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { ensureAccount } from "../../api/salary";
import { toast } from "../../store/toastStore";
import { fmtDate, greeting } from "../../utils/date";
import { copy } from "../../utils/masks";
import { formatNaira } from "../../utils/money";
import { OnboardingChecklist } from "../onboarding/OnboardingChecklist";
import { SetupWizard } from "../onboarding/SetupWizard";
import { RunNowModal } from "../rules/RunNowModal";
import { WalletCard } from "../wallets/WalletCard";
import { CreateWalletModal } from "../wallets/CreateWalletModal";
import { RecentActivity } from "./RecentActivity";
import { SalaryPartitionRing } from "./SalaryPartitionRing";

const CashFlowChart = lazy(() =>
  import("./CashFlowChart").then(({ CashFlowChart }) => ({
    default: CashFlowChart,
  }))
);

export default function DashboardPage() {
  const q = useQuery({ queryKey: ["dashboard"], queryFn: getDashboard, refetchInterval: 20000 });
  const notes = useQuery({ queryKey: ["notifications"], queryFn: listNotifications, refetchInterval: 20000 });
  const [params, setParams] = useSearchParams();
  const nav = useNavigate();
  const [wizard, setWizard] = useState(false);
  const [run, setRun] = useState(false);
  const [wallet, setWallet] = useState(false);
  const [hide, setHide] = useState(false);
  const [accountRetrying, setAccountRetrying] = useState(false);
  useEffect(() => { if (params.get("setup")) { setWizard(true); params.delete("setup"); setParams(params, { replace: true }); } }, [params, setParams]);

  if (q.isLoading) return <div className="space-y-4 py-6"><Skeleton className="h-40" /><div className="grid gap-4 md:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}</div><Skeleton className="h-72" /></div>;
  if (q.isError || !q.data) return <ErrorState message={errMsg(q.error)} onRetry={() => q.refetch()} />;
  const d = q.data;
  const approved = d.user.kyc_status === "approved";
  const lr = d.latest_run;
  const acct = d.salary_account;
  const latest = notes.data?.items[0];
  return (
    <div className="space-y-4 pb-10">
      <section className="relative -mx-4 overflow-hidden rounded-b-3xl bg-gradient-to-br from-[#05101c] via-[#0a2236] to-[#0d3a61] px-6 pb-16 pt-10 text-white sm:mx-0 sm:rounded-3xl">
        <h1 className="text-3xl font-medium">{greeting()}, {d.user.first_name}!</h1>
        <p className="mt-1 text-sm text-white/70">{new Date().toLocaleDateString("en-NG", { weekday: "long", month: "long", day: "numeric", year: "numeric" })}</p>
        {latest && <div className="mt-5 max-w-sm rounded-2xl border border-white/10 bg-white/10 p-3 text-sm backdrop-blur"><p className="text-xs text-white/60">🔔 Notification</p><p className="mt-1 font-medium">{latest.title}</p><p className="text-xs text-white/70">{latest.body}</p></div>}
        <div className="absolute right-5 top-5 flex gap-2 sm:bottom-5 sm:top-auto"><Button variant="outline" className="!border-white/30 !bg-transparent !text-white" onClick={() => download("/statements", "paysplit-statement.csv", { format: "csv" }).catch(() => toast.err("Couldn't export."))}>Export ⬆</Button><Button onClick={() => setWallet(true)}>+ Create Wallet</Button></div>
      </section>

      {d.onboarding.percent < 100 && <OnboardingChecklist data={d.onboarding} onSetup={() => setWizard(true)} />}
      {!!d.unsplit_count && approved && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm"><span><b>Salary is waiting.</b> {d.unsplit_count} payment{d.unsplit_count > 1 ? "s haven't" : " hasn't"} been split yet.</span><Button variant="dark" onClick={() => setRun(true)}>▶ Run Now</Button></div>
      )}

      <div className="-mt-12 grid gap-3 px-1 sm:mx-4 md:grid-cols-[1.3fr_1fr_1fr_1fr]">
        <div className="card p-4"><p className="text-xs text-ink-soft">Salary Account Balance</p>
          <p className="mt-1 flex items-center gap-2 font-display text-3xl font-semibold">{hide ? "₦••••••" : formatNaira(d.salary_balance)}<button aria-label={hide ? "Show balance" : "Hide balance"} className="text-base text-ink-faint" onClick={() => setHide(!hide)}>{hide ? "🙈" : "👁"}</button></p>
          {acct?.account_number ? <p className="mt-1 text-xs text-ink-faint">{acct.bank_name} · <button className="text-brand" onClick={async () => (await copy(acct.account_number!)) && toast.ok("Account number copied")}>{acct.account_number} ⧉</button></p>
            : approved ? <div className="mt-2 space-y-2 text-xs"><p className="text-ink-faint">Your dedicated salary account is still being set up. You can retry the account setup below.</p><Button className="!px-3 !py-1.5 text-xs" loading={accountRetrying} onClick={async () => { setAccountRetrying(true); try { await ensureAccount(); await q.refetch(); toast.ok("Salary account setup updated."); } catch (e) { toast.err(errMsg(e)); } finally { setAccountRetrying(false); } }}>Retry account setup</Button></div>
              : <p className="mt-1 text-xs text-ink-faint">Complete KYC to get your dedicated account number.</p>}</div>
        <StatCard title="Split Allocation" value={formatNaira(d.split_allocation.amount)} sub={<>{d.split_allocation.rules} active rule{d.split_allocation.rules === 1 ? "" : "s"} · <span className="text-emerald-600">{d.split_allocation.pct_of_salary}% of salary</span></>} onClick={() => nav("/rules")} />
        <StatCard title="Total in Wallets" value={formatNaira(d.total_in_wallets)} sub={`${d.wallet_count} wallets · ${d.target_wallets} with targets`} onClick={() => nav("/destinations")} />
        <StatCard title="Expected Next Salary" value={d.next_expected_date ? fmtDate(d.next_expected_date) : "Not set"} sub={<>Estimate · <span className={d.fund_status === "received" ? "text-emerald-600" : "text-amber-600"}>{d.fund_status === "received" ? "Salary received this month" : "Salary awaited"}</span></>} />
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <section className="card p-4"><div className="flex items-center justify-between"><div><h2 className="font-semibold">Salary Allocation &amp; Split Cash Flow</h2><p className="text-xs text-ink-faint">Last 9 months</p></div></div><div className="mt-3"><Suspense
            fallback={
              <div
                className="h-64 animate-pulse rounded-xl bg-slate-100"
                role="status"
                aria-label="Loading cash flow chart"
              />
            }
          >
            <CashFlowChart data={d.cashflow} />
          </Suspense></div></section>
        <section className="card p-4"><div className="mb-3 flex items-center justify-between"><h2 className="font-semibold">Salary Partition</h2><Link to="/rules" className="text-xs text-brand">See rules ›</Link></div>
          <SalaryPartitionRing wallets={lr?.to_wallets ?? 0} beneficiaries={lr?.to_beneficiaries ?? 0} remaining={lr ? lr.remaining : d.salary_balance} />
          {lr && <p className="mt-3 flex items-center justify-between text-xs text-ink-faint">Latest split <StatusBadge status={lr.status} /></p>}</section>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <RecentActivity />
        <section className="card p-3"><div className="flex items-center justify-between p-2"><h2 className="font-semibold">Wallets</h2><Link to="/destinations" className="text-xs text-brand">View all ›</Link></div>
          {d.wallets.length ? <div className="space-y-2">{d.wallets.map((w) => <WalletCard key={w.id} w={w} />)}</div>
            : <EmptyState title="No wallet yet" text="You have no wallet to display. Create a wallet." action={<Button onClick={() => setWallet(true)}>Create Wallet</Button>} />}</section>
      </div>
      {wizard && <SetupWizard onClose={() => setWizard(false)} />}
      {run && <RunNowModal onClose={() => setRun(false)} />}
      <CreateWalletModal open={wallet} onClose={() => setWallet(false)} />
    </div>
  );
}
