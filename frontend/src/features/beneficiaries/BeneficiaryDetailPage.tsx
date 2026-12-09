import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { getBeneficiary } from "../../api/beneficiaries";
import { errMsg } from "../../api/client";
import { listRules } from "../../api/rules";
import { listTransactions } from "../../api/transactions";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { ErrorState } from "../../components/ui/ErrorState";
import { Skeleton } from "../../components/ui/Skeleton";
import { toast } from "../../store/toastStore";
import { fmtDate } from "../../utils/date";
import { copy } from "../../utils/masks";
import { formatNaira, ruleValueLabel } from "../../utils/money";
import { RuleFormModal } from "../rules/RuleFormModal";
import { TransactionsTable } from "../transactions/TransactionsTable";

export default function BeneficiaryDetailPage() {
  const id = Number(useParams().id);
  const qc = useQueryClient();
  const b = useQuery({ queryKey: ["beneficiary", id], queryFn: () => getBeneficiary(id) });
  const rules = useQuery({ queryKey: ["rules"], queryFn: listRules });
  const paid = useQuery({ queryKey: ["bene-paid", id], queryFn: () => listTransactions({ beneficiary_id: id, status: "successful", page_size: 100 }) });
  const [ruleOpen, setRuleOpen] = useState(false);
  if (b.isLoading) return <div className="space-y-3 py-10"><Skeleton className="h-8 w-48" /><Skeleton className="h-64" /></div>;
  if (b.isError || !b.data) return <ErrorState message={errMsg(b.error)} onRetry={() => b.refetch()} />;
  const x = b.data;
  const rule = rules.data?.find((r) => r.beneficiary_id === id);
  const total = (paid.data?.items ?? []).reduce((s, t) => s + t.amount, 0);
  return (
    <>
      <PageHeader title="Destinations" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Destinations", to: "/destinations" }, { label: x.name }]} />
      <div className="card grid gap-4 p-4 lg:grid-cols-[320px_1fr]">
        <div className="space-y-3">
          <h2 className="text-lg font-semibold">← {x.name}</h2>
          <div className="rounded-2xl bg-gradient-to-b from-brand-soft to-white p-4"><p className="text-xs text-ink-soft">Total Allocated</p><p className="font-display text-2xl font-semibold">{formatNaira(total)}</p><p className="text-xs text-ink-faint">Cumulative salary split</p></div>
          <div className="rounded-xl border border-slate-200 p-3">
            <h3 className="font-semibold">Linked Rule</h3>
            {rule ? <><p className="mt-2 text-xs text-ink-faint">Allocation Method &amp; Value</p><p className="font-display text-xl font-semibold">{ruleValueLabel(rule.method, rule.value)}</p></> : <p className="mt-1 text-sm text-ink-soft">No rule yet.</p>}
            <Button variant="outline" className="mt-2 w-full" onClick={() => setRuleOpen(true)}>{rule ? "↻ Reconfigure Rule" : "+ Create Rule"}</Button>
            {rule && <p className="mt-2 text-xs text-ink-faint">Last Modified: {fmtDate(rule.created_at)}</p>}
          </div>
          <div className="rounded-xl border border-slate-200 p-3 text-sm">
            <div className="flex items-start justify-between"><div><p className="text-xs text-ink-faint">Account Number:</p><p className="font-display text-2xl font-semibold">{x.account_number}</p></div>
              <button aria-label="Copy account number" className="text-brand" onClick={async () => (await copy(x.account_number)) && toast.ok("Account number copied")}>⧉</button></div>
            {[["Account Name", x.name], ["Bank Name", x.bank_name], ["Category", x.category], ["Narration", x.narration ?? "-"]].map(([k, v]) => <div key={k} className="mt-2"><p className="text-xs text-ink-faint">{k}:</p><p className="font-medium">{v}</p></div>)}
          </div>
        </div>
        <div className="panel"><h3 className="px-2 pb-2 font-semibold">Transfer History</h3><div className="rounded-xl bg-white"><TransactionsTable pager query={{ beneficiary_id: id }} empty={{ title: "No transfers yet", text: "Transfers appear here once a salary split pays this beneficiary." }} /></div></div>
      </div>
      {ruleOpen && <RuleFormModal open onClose={() => setRuleOpen(false)} initial={rule} beneficiaryId={id} onDone={() => { qc.invalidateQueries({ queryKey: ["rules"] }); qc.invalidateQueries({ queryKey: ["beneficiary", id] }); }} />}
    </>
  );
}
