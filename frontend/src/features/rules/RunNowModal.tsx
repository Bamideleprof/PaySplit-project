import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { previewRunNow, runNow } from "../../api/splits";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { ErrorState } from "../../components/ui/ErrorState";
import { Modal } from "../../components/ui/Modal";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { toast } from "../../store/toastStore";
import type { Run } from "../../types";
import { formatNaira } from "../../utils/money";

export function RunNowModal({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const p = useQuery({ queryKey: ["run-now-preview"], queryFn: previewRunNow });
  const [result, setResult] = useState<Run[] | null>(null);
  const m = useMutation({
    mutationFn: runNow,
    onSuccess: (r) => { setResult(r); ["dashboard", "wallets", "transactions", "splits", "rules"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
    onError: (e) => toast.err(errMsg(e)),
  });
  return (
    <Modal open onClose={onClose} title={result ? "Split result" : "Run split now"} subtitle={result ? undefined : "Review what will happen before you confirm."} wide>
      {p.isLoading && <Skeleton className="h-32" />}
      {p.isError && <ErrorState message={errMsg(p.error)} onRetry={() => p.refetch()} />}
      {!result && p.data && (
        <div className="space-y-4">
          {!p.data.length && <p className="text-sm text-ink-soft">There's no unsplit salary right now.</p>}
          {p.data.map((s) => (
            <div key={s.reference} className="rounded-xl border border-slate-200 p-3 text-sm">
              <p className="font-medium">Salary {s.reference}: {formatNaira(s.salary_amount)}</p>
              <table className="mt-2 w-full text-left text-xs"><thead><tr className="text-ink-faint"><th className="py-1">Rule</th><th>Destination</th><th>Priority</th><th className="text-right">Amount</th><th className="text-right">Outcome</th></tr></thead>
                <tbody>{s.allocations.map((a) => <tr key={a.rule_name} className="border-t border-slate-100"><td className="py-1.5">{a.rule_name}</td><td>{a.destination}</td><td>{a.priority}</td><td className="text-right">{formatNaira(a.requested)}</td><td className="text-right"><StatusBadge status={a.status === "will_run" ? "pending" : "skipped"} /></td></tr>)}</tbody></table>
              <p className="mt-2 text-xs text-ink-soft">Stays in your salary account: <b>{formatNaira(s.remaining)}</b></p>
            </div>
          ))}
          {!!p.data.length && !p.data.some((s) => s.allocations.length) && <p className="text-sm text-amber-700">You have no active rules. Activate a rule first.</p>}
          <div className="grid grid-cols-2 gap-2"><Button variant="outline" onClick={onClose}>Cancel</Button><Button loading={m.isPending} disabled={!p.data.some((s) => s.allocations.length)} onClick={() => m.mutate()}>Confirm &amp; run</Button></div>
        </div>
      )}
      {result && (
        <div className="space-y-3 text-sm">
          {result.map((r) => (
            <div key={r.id} className="rounded-xl border border-slate-200 p-3">
              <div className="flex items-center justify-between"><b>{r.reference}</b><StatusBadge status={r.status} /></div>
              <ul className="mt-2 space-y-1 text-xs">{r.allocations?.map((a) => <li key={a.id} className="flex justify-between"><span>{a.rule_name} → {a.destination}</span><span>{formatNaira(a.allocated || a.requested)} <StatusBadge status={a.status} /></span></li>)}</ul>
            </div>
          ))}
          <Button className="w-full" onClick={onClose}>Done</Button>
        </div>
      )}
    </Modal>
  );
}
