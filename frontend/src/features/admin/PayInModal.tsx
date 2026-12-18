import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  getPayinInfo,
  getPayinStatus,
  reconcilePayin,
  salaryTransactions,
  startPayin,
  type AdminPayin,
} from "../../api/admin";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { Skeleton } from "../../components/ui/Skeleton";
import { toast } from "../../store/toastStore";
import type { AdminUserRow, SalaryRow } from "../../types";
import { copy } from "../../utils/masks";
import { formatNaira, parseNaira, ruleValueLabel } from "../../utils/money";

export function PayInModal({ user, onClose }: { user: AdminUserRow; onClose: () => void }) {
  const info = useQuery({ queryKey: ["payin", user.id], queryFn: () => getPayinInfo(user.id) });
  const [amount, setAmount] = useState(user.expected_salary ? String(user.expected_salary / 100) : "");
  const [payinId, setPayinId] = useState<number | null>(null);
  const [payin, setPayin] = useState<AdminPayin | null>(null);
  const [candidate, setCandidate] = useState<SalaryRow | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [reconciling, setReconciling] = useState(false);

  useEffect(() => {
    if (payinId === null) return;

    let active = true;
    let timer: ReturnType<typeof setInterval> | undefined;

    const poll = async () => {
      try {
        const current = await getPayinStatus(payinId);
        if (!active) return;
        setPayin(current);

        if (
          current.status === "review_required" ||
          current.status === "ambiguous"
        ) {
          const rows = await salaryTransactions(user.email);
          if (!active) return;

          const match = rows.find((row) =>
            row.status === "successful" &&
            row.email.toLowerCase() === user.email.toLowerCase() &&
            row.amount === current.amount_kobo &&
            !!current.candidate_provider_reference &&
            row.provider_reference === current.candidate_provider_reference
          );
          setCandidate(match ?? null);
        } else {
          setCandidate(null);
        }
      } catch {
        // Keep the last known status and retry on the next polling interval.
      }
    };

    void poll();
    timer = setInterval(() => void poll(), 4000);

    return () => {
      active = false;
      if (timer) clearInterval(timer);
    };
  }, [payinId, user.email]);

  const record = async () => {
    const n = parseNaira(amount);
    if (!(n > 0)) {
      setErr("Enter a valid amount.");
      return;
    }
    setBusy(true);
    setErr("");

    try {
      const created = await startPayin(user.id, n);
      setPayinId(created.payin_id);
      setPayin({
        payin_id: created.payin_id,
        status: created.status,
        amount_kobo: created.amount_kobo,
        candidate_provider_reference: null,
        provider_reference: null,
        transaction_id: null,
        confirmed_by: null,
        created_at: "",
        confirmed_at: null,
        split_status: null,
      });
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  };

  const confirmCandidate = async () => {
    if (!payinId || !candidate) return;

    setReconciling(true);
    setErr("");

    try {
      await reconcilePayin(payinId, candidate.id);
      const updated = await getPayinStatus(payinId);
      setPayin(updated);
      setCandidate(null);
      toast.ok("Pay-in reconciled successfully.");
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setReconciling(false);
    }
  };

  const d = info.data;

  return (
    <Modal open onClose={onClose} title={`Pay salary: ${user.name}`} subtitle="Record and verify a salary pay-in through Paystack" wide>
      {info.isLoading && <Skeleton className="h-40" />}
      {info.isError && <p role="alert" className="text-sm text-red-600">{errMsg(info.error)}</p>}
      {d && !d.eligible && <p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800">This user can't receive a pay-in: {d.reason}.</p>}

      {d?.eligible && d.account && (
        <div className="space-y-4 text-sm">
          <div className="flex items-center justify-between rounded-xl border border-slate-200 p-3">
            <div>
              <p className="text-xs text-ink-faint">Salary account</p>
              <p className="font-display text-xl font-semibold">{d.account.account_number}</p>
              <p className="text-xs text-ink-soft">{d.account.account_name} · {d.account.bank_name}</p>
            </div>
            <button className="text-brand" aria-label="Copy account number" onClick={async () => (await copy(d.account!.account_number!)) && toast.ok("Copied")}>⧉</button>
          </div>

          <div>
            <p className="mb-1 font-medium">Active split rules</p>
            {d.rules.length ? (
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {d.rules.map((r) => (
                  <li key={r.name} className="flex justify-between px-3 py-2">
                    <span>{r.priority}. {r.name} <span className="text-xs text-ink-faint">({r.dest_type})</span></span>
                    <span>{ruleValueLabel(r.method, r.value)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="rounded-xl bg-slate-50 p-3 text-xs text-ink-soft">This user has no active rules. The salary will wait in their account.</p>
            )}
          </div>

          {!payin && (
            <>
              <Input
                label="Salary amount (₦)"
                inputMode="decimal"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
              />
              <p className="text-xs text-ink-soft">{d.instructions}</p>

              <Button className="w-full" loading={busy} onClick={record}>
                Record pay-in &amp; continue
              </Button>
            </>
          )}

          {payin && (
            <div className="space-y-3 rounded-xl border border-slate-200 p-4">
              <div className="flex justify-between gap-3">
                <span className="font-medium">Pay-in #{payin.payin_id}</span>
                <span className="font-semibold">{formatNaira(payin.amount_kobo)}</span>
              </div>

              <p>Provider status: <strong>{payin.status.replace(/_/g, " ")}</strong></p>

              {payin.status === "pending" && (
                <div className="space-y-3 rounded-xl bg-brand-soft p-4">
                  <p className="font-medium">Waiting for Paystack confirmation…</p>
                  <p className="text-xs text-ink-soft">
                    Transfer the exact amount shown above to this user's dedicated salary account.
                    This request is not confirmed until PaySplit receives and verifies Paystack's payment webhook.
                  </p>
                </div>
              )}

              {(payin.status === "review_required" || payin.status === "ambiguous") && (
                <div className="space-y-3 rounded-xl bg-amber-50 p-4">
                  <p className="font-medium text-amber-900">Provider credit found — administrator review required.</p>
                  <p className="text-xs text-amber-800">
                    The credit is not yet linked to this admin pay-in. Verify the matching transaction below before confirming.
                  </p>

                  {candidate ? (
                    <div className="space-y-2 rounded-lg border border-amber-200 bg-white p-3">
                      <p>Transaction: <strong>#{candidate.id}</strong></p>
                      <p>Amount: <strong>{formatNaira(candidate.amount)}</strong></p>
                      <p>Reference: <strong>{candidate.provider_reference}</strong></p>
                      <Button className="w-full" loading={reconciling} onClick={confirmCandidate}>
                        Confirm matching credit
                      </Button>
                    </div>
                  ) : (
                    <p className="text-xs text-amber-800">No exact matching successful transaction is visible yet. The system will keep checking.</p>
                  )}
                </div>
              )}

              {payin.status === "confirmed" && (
                <div className="space-y-3 rounded-xl bg-emerald-50 p-4">
                  <p className="font-medium text-emerald-800">Pay-in confirmed and reconciled ✓</p>
                  <p>Transaction: #{payin.transaction_id}</p>
                  <p>Provider reference: {payin.provider_reference}</p>
                  <p>Split status: <strong>{payin.split_status ?? "Waiting for worker"}</strong></p>
                  <Link to={`/admin/users/${user.id}`} onClick={onClose} className="inline-block rounded-xl bg-ink px-4 py-2 text-sm text-white">
                    View the split result →
                  </Link>
                </div>
              )}

              {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
              <p className="text-xs text-ink-soft">This panel checks the specific pay-in request automatically every four seconds.</p>
            </div>
          )}

          {!payin && err && <p role="alert" className="text-sm text-red-600">{err}</p>}
        </div>
      )}
    </Modal>
  );
}
