import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { errMsg } from "../../api/client";
import { listRules } from "../../api/rules";
import { deleteWallet, getWallet } from "../../api/wallets";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { ErrorState } from "../../components/ui/ErrorState";
import { Modal } from "../../components/ui/Modal"; // <-- Added Modal import
import { Skeleton } from "../../components/ui/Skeleton";
import { StatCard } from "../../components/ui/StatCard";
import { toast } from "../../store/toastStore";
import { fmtDate } from "../../utils/date";
import { formatNaira, ruleValueLabel } from "../../utils/money";
import { RuleFormModal } from "../rules/RuleFormModal";
import { TransactionsTable } from "../transactions/TransactionsTable";
import { CreateWalletModal } from "./CreateWalletModal";
import { MoveToSalaryModal } from "./MoveToSalaryModal";

export default function WalletDetailPage() {
  const id = Number(useParams().id);
  const nav = useNavigate();
  const qc = useQueryClient();
  const w = useQuery({ queryKey: ["wallet", id], queryFn: () => getWallet(id) });
  const rules = useQuery({ queryKey: ["rules"], queryFn: listRules });
  
  const [edit, setEdit] = useState(false);
  const [move, setMove] = useState(false);
  const [ruleOpen, setRuleOpen] = useState(false);
  
  // State for the custom delete modal
  const [deleteOpen, setDeleteOpen] = useState(false);

  const del = useMutation({ 
    mutationFn: () => deleteWallet(id), 
    onSuccess: () => { 
      qc.invalidateQueries({ queryKey: ["wallets"] }); 
      toast.ok("Wallet removed"); 
      nav("/destinations"); 
    }, 
    onError: (e) => {
      toast.err(errMsg(e));
      setDeleteOpen(false); // Close modal on error so they can try again or cancel
    } 
  });

  if (w.isLoading) return <div className="space-y-3 py-10"><Skeleton className="h-8 w-48" /><Skeleton className="h-40" /></div>;
  if (w.isError || !w.data) return <ErrorState message={errMsg(w.error)} onRetry={() => w.refetch()} />;
  
  const x = w.data;
  const rule = rules.data?.find((r) => r.wallet_id === id);
  const refresh = () => { qc.invalidateQueries({ queryKey: ["wallet", id] }); qc.invalidateQueries({ queryKey: ["rules"] }); };
  
  return (
    <>
      <PageHeader title="Destinations" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Destinations", to: "/destinations" }, { label: x.name }]} />
      <div className="card space-y-4 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">← {x.name}</h2>
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => setEdit(true)}>Edit Wallet</Button>
            <Button onClick={() => setMove(true)} disabled={x.balance <= 0}>Move</Button>
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard title="Available Balance" value={formatNaira(x.balance)} sub="Available in wallet" />
          <StatCard title="Total Allocated" value={formatNaira(x.total_allocated)} sub="Cumulative salary split" />
          <StatCard title="Total Moved back" value={formatNaira(x.total_moved_back)} sub="Transferred to main salary" />
          <StatCard title="Goal Progress Target" value={x.target_amount ? `${x.progress_pct}%` : "No target"} sub={x.target_amount ? `Target: ${formatNaira(x.target_amount)}` : "Targets never lock your money"} />
        </div>
        <div>
          <h3 className="mb-2 font-semibold">Linked Rule</h3>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-3">
            {rule ? <div><p className="text-xs text-ink-faint">Allocation Method/Value</p><p className="font-display text-xl font-semibold">{ruleValueLabel(rule.method, rule.value)} <span className="text-xs font-normal text-ink-faint">· priority {rule.priority} · {rule.status}</span></p></div>              : <p className="text-sm text-ink-soft">No split rule yet. Create one to send salary here automatically.</p>}
            <div className="flex items-center gap-3 text-xs text-ink-faint">{rule && <>Last Modified: {fmtDate(rule.created_at)}</>}<Button variant="outline" onClick={() => setRuleOpen(true)}>{rule ? "↻ Reconfigure Rule" : "+ Create Rule"}</Button></div>
          </div>
        </div>
        <div className="panel"><h3 className="px-2 pb-2 font-semibold">Wallet Transaction History</h3><div className="rounded-xl bg-white"><TransactionsTable pager query={{ wallet_id: id }} empty={{ title: "No activity in this wallet yet" }} /></div></div>
        
        {/* Changed to trigger the modal state instead of confirm() */}
        <button className="text-xs text-red-600 hover:underline" onClick={() => setDeleteOpen(true)}>Remove wallet</button>
      </div>

      <CreateWalletModal open={edit} onClose={() => setEdit(false)} initial={x} onDone={(_, r) => { refresh(); if (r) setRuleOpen(true); }} />
      {move && <MoveToSalaryModal wallet={x} onClose={() => setMove(false)} />}
      {ruleOpen && <RuleFormModal open onClose={() => setRuleOpen(false)} initial={rule} walletId={id} onDone={refresh} />}

      {/* --- NEW CUSTOM DELETE MODAL --- */}
      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Remove Wallet">
        <div className="p-2">
          <h3 className="text-lg font-bold text-slate-900 mb-2">Remove Wallet</h3>
          <p className="text-slate-600 mb-6">
            Are you sure you want to remove <span className="font-semibold text-slate-900">{x.name}</span>? Its transaction history stays on record.
          </p>
          <div className="flex justify-end gap-3">
            <Button variant="primary" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button 
              className="bg-red-600 hover:bg-red-700 text-white" 
              onClick={() => del.mutate()}
              disabled={del.isPending}
            >
              {del.isPending ? "Removing..." : "Remove"}
            </Button>
          </div>
        </div>
      </Modal>
      {/* ------------------------------- */}
    </>
  );
}