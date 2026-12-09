import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { moveToSalary } from "../../api/wallets";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { toast } from "../../store/toastStore";
import type { Wallet } from "../../types";
import { formatNaira, parseNaira } from "../../utils/money";

export function MoveToSalaryModal({ wallet, onClose }: { wallet: Wallet; onClose: () => void }) {
  const qc = useQueryClient();
  const key = useRef(crypto.randomUUID()); // one key per open dialog: a double click can't move the money twice
  const [amount, setAmount] = useState("");
  const [step, setStep] = useState<"form" | "confirm">("form");
  const [err, setErr] = useState("");
  const n = parseNaira(amount);
  const m = useMutation({
    mutationFn: () => moveToSalary(wallet.id, n, key.current),
    onSuccess: () => { ["wallets", "wallet", "dashboard", "transactions"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); toast.ok("Moved to your salary account"); onClose(); },
    onError: (e) => { setErr(errMsg(e)); setStep("form"); },
  });
  const next = () => {
    if (!(n > 0)) return setErr("Enter an amount greater than zero.");
    if (n * 100 > wallet.balance) return setErr("That's more than the available balance in this wallet.");
    setErr(""); setStep("confirm");
  };
  return (
    <Modal open onClose={onClose} title="Move to Salary Account" subtitle={`Available in ${wallet.name}: ${formatNaira(wallet.balance)}`}>
      {step === "form" ? (
        <div className="space-y-3">
          <Input label="Amount (₦)" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} error={err} placeholder="e.g. 20,000" />
          <Button className="w-full" onClick={next}>Continue</Button>
        </div>
      ) : (
        <div className="space-y-3 text-sm">
          <dl className="divide-y divide-slate-100 rounded-xl border border-slate-200">
            {[["From", wallet.name], ["To", "Your salary account"], ["Amount", formatNaira(n * 100)], ["Fees", "None"]].map(([k, v]) => <div key={k} className="flex justify-between px-3 py-2"><dt className="text-ink-faint">{k}</dt><dd className="font-medium">{v}</dd></div>)}
          </dl>
          <div className="grid grid-cols-2 gap-2"><Button variant="outline" onClick={() => setStep("form")}>Back</Button><Button loading={m.isPending} onClick={() => m.mutate()}>Confirm move</Button></div>
        </div>
      )}
    </Modal>
  );
}
