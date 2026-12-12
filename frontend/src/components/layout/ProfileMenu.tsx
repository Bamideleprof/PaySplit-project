import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { getMe } from "../../api/auth";
import { useAuth } from "../../store/authStore";
import { copy } from "../../utils/masks";
import { Button } from "../ui/Button";
import { Modal } from "../ui/Modal";
import { toast } from "../../store/toastStore";

export function ProfileMenu({ admin }: { admin?: boolean }) {
  const [open, setOpen] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const nav = useNavigate();
  const logout = useAuth((s) => s.logout);
  const me = useQuery({ queryKey: ["me"], queryFn: getMe });
  const acct = me.data?.salary_account;

  // Fixed logout function
  const out = () => { 
    setConfirm(false); // Close the modal
    setOpen(false);    // Close the dropdown
    logout();          // Clear the JWT token
    nav(admin ? "/admin/login" : "/", { replace: true }); // Redirect to landing page
  };

  return (
    <div className="relative">
      <button onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open}
        className="flex items-center gap-2 rounded-full border border-slate-200 bg-white py-1 pl-1 pr-3 text-sm">
        <span className="grid h-7 w-7 place-items-center rounded-full bg-ink text-xs font-semibold text-white">{me.data?.first_name?.[0] ?? "?"}</span>
        {me.data?.first_name ?? "Account"}
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-40 mt-2 w-72 rounded-2xl border border-slate-200 bg-white p-4 shadow-xl">
          <p className="font-medium">{me.data?.first_name} {me.data?.last_name}</p>
          <p className="text-xs text-ink-faint">{admin ? "Super Admin" : `Tier ${me.data?.tier ?? 1}`}</p>
          {!admin && acct?.account_number && (
            <div className="mt-3 space-y-2 border-t border-slate-100 pt-3 text-sm">
              <div className="flex items-start justify-between">
                <div><p className="text-xs text-ink-faint">Account Number</p><p className="font-display text-lg font-semibold">{acct.account_number}</p></div>
                <button aria-label="Copy account number" className="text-brand" onClick={async () => (await copy(acct.account_number!)) && toast.ok("Account number copied")}>⧉</button>
              </div>
              <div><p className="text-xs text-ink-faint">Account Name</p><p>{acct.account_name}</p></div>
              <div><p className="text-xs text-ink-faint">Bank Name</p><p>{acct.bank_name} / PaySplit</p></div>
            </div>
          )}
          <div className="mt-4 grid grid-cols-2 gap-2">
            <Button variant="outline" onClick={() => { setOpen(false); setConfirm(true); }}>Log Out</Button>
            <Button onClick={() => { setOpen(false); nav(admin ? "/admin/settings" : "/settings"); }}>View Profile</Button>
          </div>
        </div>
      )}
      <Modal open={confirm} onClose={() => setConfirm(false)} title="Sign out of PaySplit?" subtitle="You'll need to sign in again to access your account.">
        <div className="grid grid-cols-2 gap-2">
          <Button variant="outline" onClick={() => setConfirm(false)}>Cancel</Button>
          <Button onClick={out}>Sign out</Button>
        </div>
      </Modal>
    </div>
  );
}