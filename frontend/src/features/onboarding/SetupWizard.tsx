import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { saveIncome } from "../../api/salary";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { Select } from "../../components/ui/Select";
import { ordinal } from "../../utils/date";
import { parseNaira } from "../../utils/money";
import { BeneficiaryForm } from "../beneficiaries/AddBeneficiaryModal";
import { RuleForm } from "../rules/RuleFormModal";
import { WalletForm } from "../wallets/CreateWalletModal";

const STEPS = [["Income", "Salary Info"], ["Wallets", "Savings Pocket"], ["Recipients", "Beneficiary"], ["Rules", "Split Strategy"]];

export function SetupWizard({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const [step, setStep] = useState(0);
  const [employer, setEmployer] = useState("");
  const [salary, setSalary] = useState("");
  const [payday, setPayday] = useState("28");
  const [walletId, setWalletId] = useState<number | undefined>();
  const [beneId, setBeneId] = useState<number | undefined>();
  const [err, setErr] = useState("");
  const income = useMutation({
    mutationFn: () => saveIncome({ employer: employer || undefined, monthly_salary: salary ? parseNaira(salary) : undefined, payday: Number(payday) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["salary"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); setStep(1); },
    onError: (e) => setErr(errMsg(e)),
  });
  const finish = () => { ["dashboard", "rules", "wallets", "beneficiaries"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); onClose(); };
  return (
    <Modal open onClose={onClose} title="Configure your Salary Partitions" subtitle="Complete these 4 steps to activate automated payroll distribution." wide>
      <ol className="mb-4 flex items-start justify-between gap-1 text-center text-[11px]">
        {STEPS.map(([t, s], i) => <li key={t} className="flex-1"><span className={`mx-auto mb-1 grid h-8 w-8 place-items-center rounded-lg text-xs ${i <= step ? "bg-brand text-white" : "bg-slate-100 text-ink-faint"}`}>{i + 1}</span><b className="block">{t}</b><span className="text-ink-faint">{s}</span></li>)}
      </ol>
      {step === 0 && (
        <div className="space-y-3">
          <h3 className="font-semibold">Salary Income Source</h3>
          <Input label="Employer" placeholder="e.g. Talent Nation" value={employer} onChange={(e) => setEmployer(e.target.value)} />
          <div className="grid gap-3 sm:grid-cols-2">
            <Input label="Monthly Salary Amount (estimate)" inputMode="decimal" placeholder="₦850,000" value={salary} onChange={(e) => setSalary(e.target.value)} hint="Only used for previews. Splits always use what you actually receive." />
            <Select label="Expected Payday Day of Month" value={payday} onChange={(e) => setPayday(e.target.value)} options={Array.from({ length: 31 }, (_, i) => ({ value: i + 1, label: ordinal(i + 1) }))} />
          </div>
          {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
          <div className="grid grid-cols-2 gap-2"><Button variant="outline" onClick={() => setStep(1)}>Skip</Button><Button loading={income.isPending} onClick={() => { if (salary && !(parseNaira(salary) > 0)) return setErr("Enter a valid salary amount."); setErr(""); income.mutate(); }}>Next</Button></div>
        </div>
      )}
      {step === 1 && (
        <div className="space-y-3"><h3 className="font-semibold">Create First Wallet</h3>
          <WalletForm primary="Next" hideSecondary onDone={(w) => { setWalletId(w.id); setStep(2); }} />
          <Button variant="outline" className="w-full" onClick={() => setStep(0)}>Go Back</Button> <Button variant="ghost" className="w-full" onClick={() => setStep(2)}>Skip</Button></div>
      )}
      {step === 2 && (
        <div className="space-y-3"><h3 className="font-semibold">Create First Recipient/Beneficiary</h3>
          <BeneficiaryForm primary="Save" secondary="Create Split Rule" onDone={(b) => { setBeneId(b.id); setStep(3); }} />
          <div className="grid grid-cols-2 gap-2"><Button variant="outline" onClick={() => setStep(1)}>Go Back</Button><Button variant="ghost" onClick={() => setStep(3)}>Skip</Button></div></div>
      )}
      {step === 3 && (
        <div className="space-y-3"><h3 className="font-semibold">Create First Split Rule</h3>
          <RuleForm walletId={beneId ? undefined : walletId} beneficiaryId={beneId} onDone={finish} submitLabel="Complete Setup & Launch Dashboard" />
          <div className="grid grid-cols-2 gap-2"><Button variant="outline" onClick={() => setStep(2)}>Go Back</Button><Button variant="ghost" onClick={finish}>Finish later</Button></div></div>
      )}
    </Modal>
  );
}
