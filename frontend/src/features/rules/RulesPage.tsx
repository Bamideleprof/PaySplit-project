import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { getDashboard } from "../../api/transactions";
import { errMsg } from "../../api/client";
import { deleteRule, listRules, setRuleStatus } from "../../api/rules";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { Modal } from "../../components/ui/Modal"; // <-- Added Modal import
import { StatusBadge } from "../../components/ui/StatusBadge";
import { getSalary } from "../../api/salary";
import { toast } from "../../store/toastStore";
import type { Rule } from "../../types";
import { fmtDateTime } from "../../utils/date";
import { formatNaira, ruleValueLabel } from "../../utils/money";
import { AllocationBar } from "./AllocationBar";
import { RuleFormModal } from "./RuleFormModal";
import { RunNowModal } from "./RunNowModal";

export default function RulesPage() {
  const qc = useQueryClient();
  const rules = useQuery({ queryKey: ["rules"], queryFn: listRules });
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: getDashboard });
  const salary = useQuery({ queryKey: ["salary"], queryFn: getSalary });
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [form, setForm] = useState<{ open: boolean; rule?: Rule }>({ open: false });
  const [runOpen, setRunOpen] = useState(false);
  
  // State for the custom delete modal
  const [deleteTarget, setDeleteTarget] = useState<Rule | null>(null);

  const refresh = () => ["rules", "wallets", "beneficiaries", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  
  const toggle = useMutation({ mutationFn: (r: Rule) => setRuleStatus(r.id, r.status === "active" ? "paused" : "active"), onSuccess: refresh, onError: (e) => toast.err(errMsg(e)) });
  
  // Updated mutation to close the modal on success or error
  const del = useMutation({ 
    mutationFn: (id: number) => deleteRule(id), 
    onSuccess: () => { 
      refresh(); 
      toast.ok("Rule deleted. Past splits stay on record."); 
      setDeleteTarget(null);
    },
    onError: (e) => {
      toast.err(errMsg(e));
      setDeleteTarget(null);
    }
  });

  const baseline = dash.data?.latest_run?.salary_amount ?? salary.data?.expected_salary ?? 0;
  const active = (rules.data ?? []).filter((r) => r.status === "active");
  const allocated = active.reduce((s, r) => s + (r.method === "fixed" ? r.value : Math.floor((baseline * r.value) / 10000)), 0);
  const rows = (rules.data ?? []).filter((r) => (filter === "all" || r.status === filter) && (r.name + r.destination).toLowerCase().includes(search.toLowerCase()));
  
  const cols: Column<Rule>[] = [
    { header: "Rule Name", cell: (r) => <span className="font-medium">{r.name}</span> },
    { header: "Destination", cell: (r) => r.destination },
    { header: "Method", cell: (r) => ruleValueLabel(r.method, r.value) },
    { header: "Priority", cell: (r) => r.priority },
    { header: "Status", cell: (r) => <StatusBadge status={r.status} /> },
    { header: "Date Created", cell: (r) => <span className="whitespace-nowrap text-xs">{fmtDateTime(r.created_at)}</span> },
    { header: "Allocated This Month", cell: (r) => formatNaira(r.allocated_this_month) },
    { header: "Action", className: "text-right", cell: (r) => (
      <span className="flex justify-end gap-2 whitespace-nowrap">
        <button className="text-xs text-brand" onClick={() => toggle.mutate(r)}>{r.status === "active" ? "Pause" : "Activate"}</button>
        <button aria-label={`Edit ${r.name}`} onClick={() => setForm({ open: true, rule: r })}>✎</button>
        {/* Changed onClick to trigger the modal state */}
        <button aria-label={`Delete ${r.name}`} className="text-red-500 hover:text-red-700" onClick={() => setDeleteTarget(r)}>🗑</button>
      </span>) },
  ];

  return (
    <>
      <PageHeader title="Split Rules" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Split Rules" }]}
        action={<div className="flex gap-2"><Link to="/splits" className="grid place-items-center rounded-xl border border-slate-200 bg-white px-4 text-sm">Split history</Link>{!!dash.data?.unsplit_count && <Button variant="dark" onClick={() => setRunOpen(true)}>▶ Run Now</Button>}<Button onClick={() => setForm({ open: true })}>+ Add New Rule</Button></div>} />
      
      <div className="card space-y-4 p-4">
        <div className="rounded-2xl bg-gradient-to-b from-brand-soft to-white p-4">
          <div className="flex flex-wrap justify-between gap-3">
            <div><p className="text-xs text-ink-soft">Monthly Salary Baseline</p><p className="font-display text-2xl font-semibold">{baseline ? formatNaira(baseline) : "Not set"}</p>{!baseline && <p className="text-xs text-ink-faint">Set your expected salary in Settings to preview allocation.</p>}</div>
            <div className="flex gap-6 text-right"><div><p className="text-xs text-ink-soft">Total Allocated</p><p className="font-semibold">{formatNaira(allocated)}</p></div><div><p className="text-xs text-ink-soft">Stays in Salary Account</p><p className="font-semibold text-emerald-600">{formatNaira(Math.max(0, baseline - allocated))}</p></div></div>
          </div>
          <div className="mt-4"><AllocationBar rules={rules.data ?? []} baseline={baseline} /></div>
        </div>
        
        <div className="panel">
          <div className="flex flex-wrap items-center justify-between gap-2 px-2 pb-2"><h2 className="font-semibold">All Salary Rules</h2>
            <div className="flex items-center gap-2"><input className="field !w-40 !py-1.5" aria-label="Search rules" placeholder="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
              <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs">{["all", "active", "paused", "draft"].map((k) => <button key={k} onClick={() => setFilter(k)} className={`rounded-md px-3 py-1 capitalize ${filter === k ? "bg-white shadow" : ""}`}>{k}</button>)}</div></div></div>
          
          <div className="rounded-xl bg-white"><DataTable columns={cols} rows={rows} rowKey={(r) => r.id} loading={rules.isLoading} error={rules.isError ? errMsg(rules.error) : null} onRetry={() => rules.refetch()}
            empty={{ title: "No split rules yet", text: "Create a wallet or beneficiary, then add a rule to send part of every salary there.", action: <Button onClick={() => setForm({ open: true })}>+ Add New Rule</Button> }} /></div>
        </div>
      </div>

      {form.open && <RuleFormModal open onClose={() => setForm({ open: false })} initial={form.rule} onDone={refresh} />}
      {runOpen && <RunNowModal onClose={() => setRunOpen(false)} />}

      {/* --- NEW CUSTOM DELETE MODAL --- */}
      <Modal open={!!deleteTarget} onClose={() => setDeleteTarget(null)} title="Delete Rule">
        <div className="p-2">
          <h3 className="text-lg font-bold text-slate-900 mb-2">Delete Rule</h3>
          <p className="text-slate-600 mb-6">
            Delete <span className="font-semibold text-slate-900">"{deleteTarget?.name}"</span>? Past splits stay on record.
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
              {del.isPending ? "Deleting..." : "Delete"}
            </Button>
          </div>
        </div>
      </Modal>
      {/* ------------------------------- */}
    </>
  );
}