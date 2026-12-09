import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { createRule, updateRule } from "../../api/rules";
import { getMe } from "../../api/auth";
import { listBeneficiaries } from "../../api/beneficiaries";
import { listWallets } from "../../api/wallets";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { Select } from "../../components/ui/Select";
import { toast } from "../../store/toastStore";
import type { Rule } from "../../types";
import { formatNaira, parseNaira } from "../../utils/money";

interface Props { initial?: Rule; walletId?: number; beneficiaryId?: number; onDone: (r: Rule) => void; submitLabel?: string }

export function RuleForm({ initial, walletId, beneficiaryId, onDone, submitLabel }: Props) {
  const qc = useQueryClient();
  const me = useQuery({ queryKey: ["me"], queryFn: getMe });
  const wallets = useQuery({ queryKey: ["wallets"], queryFn: listWallets });
  const benes = useQuery({ queryKey: ["beneficiaries"], queryFn: listBeneficiaries });
  const [name, setName] = useState(initial?.name ?? "");
  const [priority, setPriority] = useState(String(initial?.priority ?? 10));
  const [destType, setDestType] = useState<"wallet" | "beneficiary">(initial?.dest_type ?? (beneficiaryId ? "beneficiary" : "wallet"));
  const [dest, setDest] = useState<string>(String(initial?.wallet_id ?? initial?.beneficiary_id ?? walletId ?? beneficiaryId ?? ""));
  const [method, setMethod] = useState<"fixed" | "percent">(initial?.method ?? "fixed");
  const [value, setValue] = useState(initial ? String(initial.method === "percent" ? initial.value / 100 : initial.value / 100) : "");
  const [review, setReview] = useState(false);
  const [err, setErr] = useState<Record<string, string>>({});
  const approved = me.data?.kyc_status === "approved";

  const walletOpts = (wallets.data ?? []).filter((w) => !w.rule || w.id === initial?.wallet_id).map((w) => ({ value: w.id, label: `${w.name} (current bal: ${formatNaira(w.balance)})` }));
  const beneOpts = (benes.data ?? []).filter((b) => !b.rule || b.id === initial?.beneficiary_id).map((b) => ({ value: b.id, label: `${b.name} · ${b.bank_name}` }));

  const m = useMutation({
    mutationFn: (status: "draft" | "active") => {
      const body = { name, priority: Number(priority), dest_type: destType, wallet_id: destType === "wallet" ? Number(dest) : null, beneficiary_id: destType === "beneficiary" ? Number(dest) : null, method, value: parseNaira(value), status };
      return initial ? updateRule(initial.id, body) : createRule(body);
    },
    onSuccess: (r) => { ["rules", "wallets", "beneficiaries", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); toast.ok(r.status === "active" ? "Split rule activated" : "Rule saved as draft"); onDone(r); },
    onError: (e) => setErr({ form: errMsg(e) }),
  });

  const validate = () => {
    const v: Record<string, string> = {};
    if (!name.trim()) v.name = "Give this rule a name";
    if (!dest) v.dest = "Choose a destination";
    const n = parseNaira(value);
    if (!(n > 0)) v.value = "Enter a valid amount";
    else if (method === "percent" && n > 100) v.value = "Percentage can't be more than 100";
    setErr(v);
    return !Object.keys(v).length;
  };

  if (review) {
    const dl = (destType === "wallet" ? walletOpts : beneOpts).find((o) => String(o.value) === dest)?.label ?? "";
    return (
      <div className="space-y-3 text-sm">
        <p className="text-ink-soft">Review your rule before activating it.</p>
        <dl className="divide-y divide-slate-100 rounded-xl border border-slate-200">
          {[["Rule", name], ["Destination", dl], ["Method", method === "fixed" ? "Fixed amount" : "Percentage of salary"], ["Value", method === "fixed" ? formatNaira(parseNaira(value) * 100) : `${value}%`], ["Priority", `${priority} (1 runs first)`]].map(([k, v]) => (
            <div key={k} className="flex justify-between px-3 py-2"><dt className="text-ink-faint">{k}</dt><dd className="text-right font-medium">{v}</dd></div>
          ))}
        </dl>
        {err.form && <p role="alert" className="text-red-600">{err.form}</p>}
        <div className="grid grid-cols-2 gap-2"><Button variant="outline" onClick={() => setReview(false)}>Edit</Button><Button loading={m.isPending} onClick={() => m.mutate("active")}>Confirm &amp; Activate</Button></div>
      </div>
    );
  }
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-[1fr_120px]">
        <Input label="Rule Name *" placeholder="e.g. Payment for Mother" value={name} onChange={(e) => setName(e.target.value)} error={err.name} />
        <Select label="Priority *" value={priority} onChange={(e) => setPriority(e.target.value)} options={Array.from({ length: 10 }, (_, i) => ({ value: i + 1, label: String(i + 1) }))} />
      </div>
      <fieldset>
        <legend className="label">Destination Type *</legend>
        <div className="grid grid-cols-2 gap-2 text-sm">
          {([["wallet", "Move to Wallet", "Internal budget, savings account"], ["beneficiary", "Send to Beneficiary", "External bank payout"]] as const).map(([k, t, d]) => (
            <label key={k} className={`cursor-pointer rounded-xl border p-3 ${destType === k ? "border-ink" : "border-slate-200"}`}>
              <input type="radio" name="dest" className="sr-only" checked={destType === k} onChange={() => { setDestType(k); setDest(""); }} /><b>{t}</b><br /><span className="text-xs text-ink-faint">{d}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <Select label={destType === "wallet" ? "Select Wallet *" : "Select Beneficiary *"} value={dest} onChange={(e) => setDest(e.target.value)} placeholder="Choose…" options={destType === "wallet" ? walletOpts : beneOpts} error={err.dest} />
      {((destType === "wallet" ? walletOpts : beneOpts).length === 0) && <p className="text-xs text-ink-soft">No available destinations. Each wallet or beneficiary can have only one rule. Create another or edit its existing rule.</p>}
      <div>
        <p className="label">Allocation Method &amp; Value *</p>
        <div className="mb-2 inline-flex rounded-lg bg-slate-100 p-1 text-xs">
          {([["fixed", "Fix Amount (₦)"], ["percent", "Percentage (%)"]] as const).map(([k, l]) => <button key={k} type="button" onClick={() => setMethod(k)} aria-pressed={method === k} className={`rounded-md px-3 py-1 ${method === k ? "bg-white shadow" : ""}`}>{l}</button>)}
        </div>
        <Input inputMode="decimal" placeholder={method === "fixed" ? "e.g. ₦30,000" : "e.g. 10"} value={value} onChange={(e) => setValue(e.target.value)} error={err.value} hint={method === "percent" ? "Percentages use your original salary payment as the base." : undefined} />
      </div>
      {!approved && <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-800">Verify your identity to activate rules. You can save this one as a draft for now.</p>}
      {err.form && <p role="alert" className="text-sm text-red-600">{err.form}</p>}
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" loading={m.isPending} onClick={() => validate() && m.mutate("draft")}>Save as draft</Button>
        <Button disabled={!approved} onClick={() => validate() && setReview(true)}>{submitLabel ?? "Review & Activate"}</Button>
      </div>
    </div>
  );
}

export function RuleFormModal({ open, onClose, ...props }: Props & { open: boolean; onClose: () => void }) {
  return (
    <Modal open={open} onClose={onClose} title={props.initial ? "Reconfigure Split Rule" : "Create Split Rule"} subtitle="Configure automatic distribution of incoming funds" wide>
      <RuleForm {...props} onDone={(r) => { onClose(); props.onDone(r); }} />
    </Modal>
  );
}
