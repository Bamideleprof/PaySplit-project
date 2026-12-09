import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { beneficiaryCategories, createBeneficiary, listBanks, resolveAccount } from "../../api/beneficiaries";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { Select } from "../../components/ui/Select";
import { toast } from "../../store/toastStore";
import type { Beneficiary } from "../../types";

export function BeneficiaryForm({ onDone, primary = "Save", secondary = "Create Rule" }: { onDone: (b: Beneficiary, createRule: boolean) => void; primary?: string; secondary?: string }) {
  const qc = useQueryClient();
  const banks = useQuery({ queryKey: ["banks"], queryFn: listBanks, staleTime: 3_600_000 });
  const cats = useQuery({ queryKey: ["beneficiary-categories"], queryFn: beneficiaryCategories });
  const [bank, setBank] = useState("");
  const [acct, setAcct] = useState("");
  const [category, setCategory] = useState("Family");
  const [narration, setNarration] = useState("");
  const [name, setName] = useState("");
  const [lookupErr, setLookupErr] = useState("");
  const [looking, setLooking] = useState(false);
  const [formErr, setFormErr] = useState("");

  useEffect(() => {
    setName(""); setLookupErr("");
    if (acct.length === 10 && bank) {
      setLooking(true);
      resolveAccount(acct, bank).then((r) => setName(r.account_name)).catch((e) => setLookupErr(errMsg(e))).finally(() => setLooking(false));
    }
  }, [acct, bank]);

  const m = useMutation({
    mutationFn: (_: boolean) => createBeneficiary({ bank_code: bank, bank_name: banks.data?.find((b) => b.code === bank)?.name ?? "", account_number: acct, category, narration: narration || undefined }),
    onSuccess: (b, createRule) => { qc.invalidateQueries({ queryKey: ["beneficiaries"] }); toast.ok("Beneficiary saved"); onDone(b, createRule); },
    onError: (e) => setFormErr(errMsg(e)),
  });
  const ready = !!name && !looking;
  return (
    <div className="space-y-3">
      <Select label="Bank Name *" value={bank} onChange={(e) => setBank(e.target.value)} placeholder="e.g. Access Bank" options={(banks.data ?? []).map((b) => ({ value: b.code, label: b.name }))} />
      {banks.isError && <p role="alert" className="text-xs text-red-600">Couldn't load banks. {errMsg(banks.error)}</p>}
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <Input label="Account Number (10 Digits)" inputMode="numeric" maxLength={10} placeholder="e.g. 1234567898" value={acct} onChange={(e) => setAcct(e.target.value.replace(/\D/g, ""))} />
          <p aria-live="polite" className={`mt-1 text-xs ${lookupErr ? "text-red-600" : "text-emerald-600"}`}>{looking ? "Checking account…" : lookupErr || (name && `${name} ✓`)}</p>
        </div>
        <Select label="Select Category" value={category} onChange={(e) => setCategory(e.target.value)} options={(cats.data ?? ["Family"]).map((c) => ({ value: c, label: c }))} />
      </div>
      <Input label="Payment Narration / Reference Note (optional)" placeholder="e.g. payment for rent" value={narration} onChange={(e) => setNarration(e.target.value)} />
      {formErr && <p role="alert" className="text-sm text-red-600">{formErr}</p>}
      <div className="grid grid-cols-2 gap-2">
        <Button variant="outline" disabled={!ready} loading={m.isPending} onClick={() => m.mutate(false)}>{primary}</Button>
        <Button disabled={!ready} loading={m.isPending} onClick={() => m.mutate(true)}>{secondary}</Button>
      </div>
    </div>
  );
}

export function AddBeneficiaryModal({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone?: (b: Beneficiary, createRule: boolean) => void }) {
  return (
    <Modal open={open} onClose={onClose} title="Add Recipient/Beneficiary" wide>
      <BeneficiaryForm primary="Save Beneficiary" secondary="Save & Create Rule" onDone={(b, r) => { onClose(); onDone?.(b, r); }} />
    </Modal>
  );
}
