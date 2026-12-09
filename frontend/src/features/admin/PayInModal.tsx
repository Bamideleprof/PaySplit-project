import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { getPayinInfo, salaryTransactions, startPayin } from "../../api/admin";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { Skeleton } from "../../components/ui/Skeleton";
import { toast } from "../../store/toastStore";
import type { AdminUserRow } from "../../types";
import { copy } from "../../utils/masks";
import { formatNaira, parseNaira, ruleValueLabel } from "../../utils/money";

export function PayInModal({ user, onClose }: { user: AdminUserRow; onClose: () => void }) {
  const info = useQuery({ queryKey: ["payin", user.id], queryFn: () => getPayinInfo(user.id) });
  const [amount, setAmount] = useState(user.expected_salary ? String(user.expected_salary / 100) : "");
  const [state, setState] = useState<"form" | "waiting" | "received">("form");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const baseline = useRef<number | null>(null);

  useEffect(() => {
    if (state !== "waiting") return;
    const t = setInterval(async () => {
      try {
        const rows = await salaryTransactions(user.email);
        if (baseline.current === null) baseline.current = rows.length;
        else if (rows.length > baseline.current) { setState("received"); clearInterval(t); }
      } catch { /* keep polling */ }
    }, 4000);
    return () => clearInterval(t);
  }, [state, user.email]);

  const record = async () => {
    const n = parseNaira(amount);
    if (!(n > 0)) return setErr("Enter a valid amount.");
    setBusy(true); setErr("");
    try { baseline.current = (await salaryTransactions(user.email)).length; await startPayin(user.id, n); setState("waiting"); } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  };
  const d = info.data;
  return (
    <Modal open onClose={onClose} title={`Pay salary: ${user.name}`} subtitle="Salary pay-in test through the provider's real test flow" wide>
      {info.isLoading && <Skeleton className="h-40" />}
      {info.isError && <p role="alert" className="text-sm text-red-600">{errMsg(info.error)}</p>}
      {d && !d.eligible && <p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800">This user can't receive a pay-in: {d.reason}.</p>}
      {d?.eligible && d.account && (
        <div className="space-y-4 text-sm">
          <div className="flex items-center justify-between rounded-xl border border-slate-200 p-3"><div><p className="text-xs text-ink-faint">Salary account</p><p className="font-display text-xl font-semibold">{d.account.account_number}</p><p className="text-xs text-ink-soft">{d.account.account_name} · {d.account.bank_name}</p></div>
            <button className="text-brand" aria-label="Copy account number" onClick={async () => (await copy(d.account!.account_number!)) && toast.ok("Copied")}>⧉</button></div>
          <div><p className="mb-1 font-medium">Active split rules</p>
            {d.rules.length ? <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">{d.rules.map((r) => <li key={r.name} className="flex justify-between px-3 py-2"><span>{r.priority}. {r.name} <span className="text-xs text-ink-faint">({r.dest_type})</span></span><span>{ruleValueLabel(r.method, r.value)}</span></li>)}</ul> : <p className="rounded-xl bg-slate-50 p-3 text-xs text-ink-soft">This user has no active rules. The salary will wait in their account.</p>}</div>
          {state === "form" && <>
            <Input label="Salary amount (₦)" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} error={err} />
            <p className="text-xs text-ink-soft">{d.instructions}</p>
            <Button className="w-full" loading={busy} onClick={record}>Record pay-in &amp; continue</Button></>}
          {state === "waiting" && <div className="space-y-3 rounded-xl bg-brand-soft p-4"><p className="font-medium">Waiting for Paystack to confirm…</p><p className="text-xs text-ink-soft">Send {formatNaira(parseNaira(amount) * 100)} to the account above from the Paystack demo bank. This updates automatically once the webhook arrives. Nothing is marked successful until then.</p>
            <a className="inline-block rounded-xl bg-ink px-4 py-2 text-sm text-white" href={d.demo_bank_url} target="_blank" rel="noreferrer">Open Paystack demo bank ↗</a></div>}
          {state === "received" && <div className="space-y-3 rounded-xl bg-emerald-50 p-4"><p className="font-medium text-emerald-800">Salary received and confirmed by the provider ✓</p><Link to={`/admin/users/${user.id}`} onClick={onClose} className="inline-block rounded-xl bg-ink px-4 py-2 text-sm text-white">View the split result →</Link></div>}
        </div>
      )}
    </Modal>
  );
}
