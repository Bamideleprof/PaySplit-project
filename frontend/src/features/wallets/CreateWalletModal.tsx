import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { createWallet, updateWallet, walletCategories } from "../../api/wallets";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { Select } from "../../components/ui/Select";
import { toast } from "../../store/toastStore";
import type { Wallet } from "../../types";
import { parseNaira } from "../../utils/money";

export const COLORS: Record<string, string> = { green: "#16a34a", orange: "#f97316", purple: "#7c3aed", blue: "#2fa4f5", black: "#0b1b2b" };

export function WalletForm({ initial, onDone, primary = "Save", secondary, hideSecondary }: { initial?: Wallet; onDone: (w: Wallet, createRule?: boolean) => void; primary?: string; secondary?: string; hideSecondary?: boolean }) {
  const qc = useQueryClient();
  const cats = useQuery({ queryKey: ["wallet-categories"], queryFn: walletCategories });
  const [name, setName] = useState(initial?.name ?? "");
  const [category, setCategory] = useState(initial?.category ?? "Savings");
  const [target, setTarget] = useState(initial?.target_amount ? String(initial.target_amount / 100) : "");
  const [noTarget, setNoTarget] = useState(initial ? !initial.target_amount : false);
  const [color, setColor] = useState(initial?.accent_color ?? "green");
  const [err, setErr] = useState<Record<string, string>>({});
  const m = useMutation({
    mutationFn: (_: boolean) => {
      const t = noTarget || !target ? null : parseNaira(target);
      const body = { name, category, target_amount: t, accent_color: color };
      return initial ? updateWallet(initial.id, body) : createWallet(body);
    },
    onSuccess: (w, createRule) => { qc.invalidateQueries({ queryKey: ["wallets"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); toast.ok(initial ? "Wallet updated" : "Wallet created"); onDone(w, createRule); },
    onError: (e) => setErr({ form: errMsg(e) }),
  });
  const submit = (createRule: boolean) => {
    const v: Record<string, string> = {};
    if (!name.trim()) v.name = "Give your wallet a name";
    if (!noTarget && target && !(parseNaira(target) > 0)) v.target = "Enter a valid amount";
    setErr(v);
    if (!Object.keys(v).length) m.mutate(createRule);
  };
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Input label="Wallet Name *" placeholder="e.g. Children school fees" value={name} onChange={(e) => setName(e.target.value)} error={err.name} />
        <Select label="Select Category" value={category} onChange={(e) => setCategory(e.target.value)} options={(cats.data ?? ["Savings"]).map((c) => ({ value: c, label: c }))} />
        <div>
          <Input label="Budget Target Amount (₦)" inputMode="decimal" placeholder="e.g. ₦1,500,000" value={target} disabled={noTarget} onChange={(e) => setTarget(e.target.value)} error={err.target} />
          <label className="mt-1 flex items-center gap-2 text-xs text-ink-soft"><input type="checkbox" checked={noTarget} onChange={(e) => setNoTarget(e.target.checked)} /> No Targeted Amount</label>
        </div>
        <Select label="Accent Color" value={color} onChange={(e) => setColor(e.target.value)} options={Object.keys(COLORS).map((c) => ({ value: c, label: c[0].toUpperCase() + c.slice(1) }))} />
      </div>
      <p className="text-xs text-ink-faint">A target is just a progress marker. It never locks your money.</p>
      {err.form && <p role="alert" className="text-sm text-red-600">{err.form}</p>}
      <div className={`grid gap-2 ${hideSecondary ? "" : "grid-cols-2"}`}>
        <Button variant={hideSecondary ? "primary" : "outline"} loading={m.isPending} onClick={() => submit(false)}>{primary}</Button>
        {!hideSecondary && <Button loading={m.isPending} onClick={() => submit(true)}>{secondary ?? "Create Rule"}</Button>}
      </div>
    </div>
  );
}

export function CreateWalletModal({ open, onClose, onDone, initial }: { open: boolean; onClose: () => void; onDone?: (w: Wallet, createRule?: boolean) => void; initial?: Wallet }) {
  return (
    <Modal open={open} onClose={onClose} title={initial ? "Edit Wallet" : "Create New Wallet"} wide>
      <WalletForm initial={initial} primary={initial ? "Save changes" : "Save Wallet"} secondary={initial ? "Save and Reconfigure Rule" : "Save Wallet & Create Rule"} onDone={(w, r) => { onClose(); onDone?.(w, r); }} />
    </Modal>
  );
}
