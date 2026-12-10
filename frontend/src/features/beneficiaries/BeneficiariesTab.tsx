import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { deleteBeneficiary, listBeneficiaries } from "../../api/beneficiaries";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { Modal } from "../../components/ui/Modal"; // Ensure this path is correct
import { toast } from "../../store/toastStore";
import type { Beneficiary } from "../../types";
import { RuleFormModal } from "../rules/RuleFormModal";
import { AddBeneficiaryModal } from "./AddBeneficiaryModal";

export function BeneficiariesTab({ addOpen, setAddOpen }: { addOpen: boolean; setAddOpen: (b: boolean) => void }) {
  const q = useQuery({ queryKey: ["beneficiaries"], queryFn: listBeneficiaries });
  const qc = useQueryClient();
  const nav = useNavigate();
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [ruleFor, setRuleFor] = useState<number | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Beneficiary | null>(null);

  const del = useMutation({ 
    mutationFn: (id: number) => deleteBeneficiary(id), 
    onSuccess: () => { 
      qc.invalidateQueries({ queryKey: ["beneficiaries"] }); 
      toast.ok("Beneficiary removed"); 
      setDeleteTarget(null); 
    }, 
    onError: (e) => { 
      toast.err(errMsg(e)); 
      setDeleteTarget(null); 
    } 
  });

  const rows = (q.data ?? []).filter((b) => b.name.toLowerCase().includes(search.toLowerCase()) && (filter === "all" || (filter === "active" ? b.rule?.status === "active" : b.rule?.status === "paused")));
  
  const cols: Column<Beneficiary>[] = [
    { header: "Recipient / Entity", cell: (b) => b.name },
    { header: "Bank Name", cell: (b) => b.bank_name },
    { header: "Account Number", cell: (b) => b.account_number },
    { header: "Category", cell: (b) => <span className="chip">{b.category}</span> },
    { header: "Next split", cell: (b) => (b.rule?.status === "active" ? "On next salary" : b.rule ? "Paused" : "No rule") },
    { header: "Action", className: "text-right", cell: (b) => (
      <span className="flex justify-end gap-2" onClick={(e) => e.stopPropagation()}>
        <button aria-label={`View ${b.name}`} onClick={() => nav(`/destinations/beneficiaries/${b.id}`)}>👁</button>
        <button aria-label={`Remove ${b.name}`} className="text-red-500 hover:text-red-700" onClick={() => setDeleteTarget(b)}>🗑</button>
      </span>) },
  ];

  return (
    <div className="panel">
      <div className="flex flex-wrap items-center justify-between gap-2 px-2 pb-2">
        <h2 className="font-semibold">All Beneficiary</h2>
        <div className="flex items-center gap-2">
          <input className="field !w-40 !py-1.5" aria-label="Search beneficiaries" placeholder="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
          <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs">{["all", "active", "paused"].map((k) => <button key={k} onClick={() => setFilter(k)} className={`rounded-md px-3 py-1 capitalize ${filter === k ? "bg-white shadow" : ""}`}>{k}</button>)}</div>
        </div>
      </div>
      <div className="rounded-xl bg-white">
        <DataTable columns={cols} rows={rows} rowKey={(b) => b.id} loading={q.isLoading} error={q.isError ? errMsg(q.error) : null} onRetry={() => q.refetch()} onRowClick={(b) => nav(`/destinations/beneficiaries/${b.id}`)}
          empty={{ title: "No beneficiaries saved", text: "Save the people and businesses you pay regularly, then add a rule to pay them automatically.", action: <Button onClick={() => setAddOpen(true)}>+ Add beneficiary</Button> }} />
      </div>
      
      <AddBeneficiaryModal open={addOpen} onClose={() => setAddOpen(false)} onDone={(b, rule) => rule && setRuleFor(b.id)} />
      {ruleFor && <RuleFormModal open onClose={() => setRuleFor(null)} beneficiaryId={ruleFor} onDone={() => undefined} />}

      {/* --- NEW CUSTOM DELETE MODAL --- */}
      <Modal open={!!deleteTarget} onClose={() => setDeleteTarget(null)} title="Remove Beneficiary">
        <div className="p-2">
          <h3 className="text-lg font-bold text-slate-900 mb-2">Remove Beneficiary</h3>
          <p className="text-slate-600 mb-6">
            Are you sure you want to remove <span className="font-semibold text-slate-900">{deleteTarget?.name}</span>? Past transfers stay on record.
          </p>
          <div className="flex justify-end gap-3">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button 
              className="bg-red-600 hover:bg-red-700 text-white" 
              onClick={() => deleteTarget && del.mutate(deleteTarget.id)}
              disabled={del.isPending}
            >
              {del.isPending ? "Removing..." : "Remove"}
            </Button>
          </div>
        </div>
      </Modal>
      {/* ------------------------------- */}
    </div>
  );
}