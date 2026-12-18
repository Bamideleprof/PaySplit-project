import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useState } from "react";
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
  const bankListId = useId();
  const banks = useQuery({ queryKey: ["banks"], queryFn: listBanks, staleTime: 3_600_000 });
  const cats = useQuery({ queryKey: ["beneficiary-categories"], queryFn: beneficiaryCategories });
  const [bank, setBank] = useState("");
  const [bankSearch, setBankSearch] = useState("");
  const [bankDropdownOpen, setBankDropdownOpen] = useState(false);
  const visibleBanks = [...(banks.data ?? [])]
    .sort((a, b) => a.name.localeCompare(b.name))
    .filter((b) => {
      const query = bankSearch.trim().toLowerCase();
      if (!query) return true;
      const name = b.name.trim().toLowerCase();
      const initials = name.split(/\s+/).map((part) => part[0]).join("");
      return name.startsWith(query) || initials.startsWith(query.replace(/\s+/g, ""));
    });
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
      <div
        className="relative"
        onBlur={(event) => {
          const next = event.relatedTarget as Node | null;
          if (!next || !event.currentTarget.contains(next)) {
            setBankDropdownOpen(false);
          }
        }}
      >
        <label htmlFor={bankListId} className="label">Bank Name *</label>

        <div className="flex gap-2">
          <input
            id={bankListId}
            className="field min-w-0 flex-1"
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={bankDropdownOpen}
            aria-controls={`${bankListId}-options`}
            value={bankSearch}
            onFocus={() => setBankDropdownOpen(true)}
            onChange={(event) => {
              setBankSearch(event.target.value);
              setBank("");
              setBankDropdownOpen(true);
            }}
            onKeyDown={(event) => {
              if (event.key === "Escape") setBankDropdownOpen(false);
              if (event.key === "ArrowDown") setBankDropdownOpen(true);
            }}
            placeholder="Type to search for a bank..."
            autoComplete="off"
          />

          <button
            type="button"
            aria-label="Show all banks"
            aria-expanded={bankDropdownOpen}
            className="rounded-xl border border-slate-200 bg-white px-4 text-lg text-ink hover:bg-slate-50"
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => {
              if (!bankDropdownOpen) {
                setBankSearch("");
                setBank("");
              }
              setBankDropdownOpen(!bankDropdownOpen);
            }}
          >
            <span aria-hidden="true">▾</span>
          </button>
        </div>

        {bankDropdownOpen && (
          <div
            id={`${bankListId}-options`}
            role="listbox"
            className="absolute left-0 right-0 z-50 mt-1 max-h-60 overflow-y-auto rounded-xl border border-slate-200 bg-white py-1 shadow-lg"
          >
            {visibleBanks.length ? (
              visibleBanks.map((b) => (
                <button
                  key={b.code}
                  type="button"
                  role="option"
                  aria-selected={bank === b.code}
                  className="block w-full px-3 py-2.5 text-left text-sm text-ink hover:bg-slate-50"
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => {
                    setBank(b.code);
                    setBankSearch(b.name);
                    setBankDropdownOpen(false);
                  }}
                >
                  {b.name}
                </button>
              ))
            ) : (
              <p className="px-3 py-3 text-sm text-ink-soft">
                No banks match "{bankSearch}".
              </p>
            )}
          </div>
        )}

        {banks.isLoading && (
          <p className="mt-1 text-xs text-ink-soft">Loading banks…</p>
        )}
        {banks.isError && (
          <p role="alert" className="mt-1 text-xs text-red-600">
            Couldn't load banks. {errMsg(banks.error)}
          </p>
        )}
      </div>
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
