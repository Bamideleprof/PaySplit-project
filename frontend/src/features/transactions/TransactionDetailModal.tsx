import { download } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { toast } from "../../store/toastStore";
import type { Txn } from "../../types";
import { fmtDateTime } from "../../utils/date";
import { formatNaira } from "../../utils/money";

const TYPE_LABEL: Record<string, string> = { salary_in: "Salary received", wallet_allocation: "Wallet allocation", beneficiary_transfer: "Beneficiary transfer", wallet_to_salary: "Wallet to salary account" };

export function TransactionDetailModal({ txn, onClose }: { txn: Txn | null; onClose: () => void }) {
  if (!txn) return null;
  const dest = txn.wallet_name ?? txn.beneficiary_name ?? "Your salary account";
  const rows: [string, string][] = [
    ["Recipient / Destination", dest], ["Type", TYPE_LABEL[txn.type] ?? txn.type], ["Timestamp", fmtDateTime(txn.completed_at ?? txn.created_at)],
    ["Reference", txn.reference], ...(txn.provider_reference ? [["Provider reference", txn.provider_reference] as [string, string]] : []),
  ];
  return (
    <Modal open onClose={onClose} title="Transaction Details">
      <div className="text-center"><p className="text-xs text-ink-faint">{txn.type === "salary_in" ? "Total received" : "Total disbursed amount"}</p><p className="font-display text-3xl font-semibold">{formatNaira(txn.amount)}</p><div className="mt-1"><StatusBadge status={txn.status} /></div></div>
      {txn.failure_reason && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2 text-sm text-red-700">{txn.failure_reason}</p>}
      <dl className="mt-4 divide-y divide-slate-100 text-sm">{rows.map(([k, v]) => <div key={k} className="flex justify-between gap-3 py-2"><dt className="text-ink-faint">{k}</dt><dd className="text-right font-medium break-all">{v}</dd></div>)}</dl>
      <div className="mt-4 flex justify-end">
        <Button variant="outline" disabled={txn.status !== "successful"} title={txn.status !== "successful" ? "Receipts are available for successful transactions" : undefined}
          onClick={() => download(`/transactions/${txn.id}/receipt`, `receipt-${txn.reference}.pdf`).catch(() => toast.err("Couldn't download the receipt."))}>⬇ Export receipt</Button>
      </div>
    </Modal>
  );
}
