import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { changePassword, getMe, updateMe } from "../../api/auth";
import { errMsg } from "../../api/client";
import { getSalary, saveIncome } from "../../api/salary";
import { listWallets } from "../../api/wallets";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Select } from "../../components/ui/Select";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { toast } from "../../store/toastStore";
import { fmtDate, ordinal } from "../../utils/date";
import { copy } from "../../utils/masks";
import { formatNaira, parseNaira } from "../../utils/money";

export function PasswordCard() {
  const [cur, setCur] = useState(""); const [nw, setNw] = useState(""); const [conf, setConf] = useState(""); const [err, setErr] = useState("");
  const m = useMutation({ mutationFn: () => changePassword(cur, nw), onSuccess: () => { toast.ok("Password updated"); setCur(""); setNw(""); setConf(""); setErr(""); }, onError: (e) => setErr(errMsg(e)) });
  const go = () => { if (nw !== conf) return setErr("New passwords do not match."); setErr(""); m.mutate(); };
  return (
    <div className="space-y-3">
      <Input label="Current Password" type="password" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} />
      <div className="grid gap-3 sm:grid-cols-2"><Input label="New Password" type="password" autoComplete="new-password" value={nw} onChange={(e) => setNw(e.target.value)} hint="8+ characters, upper and lower case, a number" /><Input label="Confirm New Password" type="password" autoComplete="new-password" value={conf} onChange={(e) => setConf(e.target.value)} /></div>
      {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
      <Button variant="outline" loading={m.isPending} onClick={go}>Change password</Button>
    </div>
  );
}

export default function SettingsPage() {
  const qc = useQueryClient();
  const me = useQuery({ queryKey: ["me"], queryFn: getMe });
  const salary = useQuery({ queryKey: ["salary"], queryFn: getSalary });
  const wallets = useQuery({ queryKey: ["wallets"], queryFn: listWallets });
  const [f, setF] = useState({ first_name: "", last_name: "", phone: "" });
  const [inc, setInc] = useState({ employer: "", salary: "", payday: "" });
  const [tab, setTab] = useState<"push" | "sms" | "email">("email");
  useEffect(() => { if (me.data) setF({ first_name: me.data.first_name, last_name: me.data.last_name, phone: me.data.phone ?? "" }); }, [me.data]);
  useEffect(() => { if (salary.data) setInc({ employer: salary.data.employer ?? "", salary: salary.data.expected_salary ? String(salary.data.expected_salary / 100) : "", payday: String(salary.data.payday ?? "") }); }, [salary.data]);
  const save = useMutation({ mutationFn: () => updateMe(f), onSuccess: () => { qc.invalidateQueries({ queryKey: ["me"] }); toast.ok("Profile updated"); }, onError: (e) => toast.err(errMsg(e)) });
  const saveInc = useMutation({ mutationFn: () => saveIncome({ employer: inc.employer, monthly_salary: inc.salary ? parseNaira(inc.salary) : undefined, payday: inc.payday ? Number(inc.payday) : undefined }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["salary"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); toast.ok("Salary details updated"); }, onError: (e) => toast.err(errMsg(e)) });
  const prefs = useMutation({ mutationFn: (p: Record<string, boolean>) => updateMe({ notification_prefs: p }), onSuccess: () => qc.invalidateQueries({ queryKey: ["me"] }), onError: (e) => toast.err(errMsg(e)) });
  const m = me.data;
  const on = (k: string) => m?.notification_prefs?.[k] ?? k !== "sms";
  const acct = m?.salary_account;
  return (
    <>
      <PageHeader title="Profile & Setting" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Profile & Setting" }]} />
      <div className="card grid gap-4 p-4 lg:grid-cols-[300px_1fr]">
        <aside className="space-y-4">
          <div className="rounded-2xl bg-gradient-to-b from-brand-soft to-white p-4">
            <div className="flex items-center gap-3"><span className="grid h-14 w-14 place-items-center rounded-full bg-ink text-lg font-semibold text-white">{m?.first_name?.[0]}</span><div><p className="font-semibold">{m?.first_name} {m?.last_name}</p><p className="text-xs text-ink-faint">Tier {m?.tier}</p></div></div>
            <dl className="mt-4 space-y-1 text-sm"><div className="flex justify-between"><dt className="text-ink-faint">Account ID</dt><dd>USER{String(m?.id ?? 0).padStart(7, "0")}</dd></div><div className="flex justify-between"><dt className="text-ink-faint">Member since</dt><dd>{fmtDate(m?.created_at)}</dd></div><div className="flex justify-between"><dt className="text-ink-faint">Verification</dt><dd>{m && <StatusBadge status={m.kyc_status} />}</dd></div></dl>
            {m?.kyc_status !== "approved" && <Link to="/kyc" className="mt-3 block rounded-xl border border-brand px-3 py-2 text-center text-sm text-brand">Complete verification</Link>}
          </div>
          <div className="rounded-2xl border border-slate-200 p-4"><h2 className="font-semibold">Account Details</h2>
            {acct?.account_number ? <div className="mt-2"><div className="flex items-start justify-between"><div><p className="text-xs text-ink-faint">Account Number:</p><p className="font-display text-2xl font-semibold">{acct.account_number}</p></div><button aria-label="Copy account number" className="text-brand" onClick={async () => (await copy(acct.account_number!)) && toast.ok("Copied")}>⧉</button></div>
              <p className="mt-2 text-xs text-ink-faint">Account Name:</p><p className="text-sm font-medium">{acct.account_name}</p><p className="mt-2 text-xs text-ink-faint">Bank Name:</p><p className="text-sm font-medium">{acct.bank_name} / PaySplit</p></div>
              : <p className="mt-2 text-sm text-ink-soft">{m?.kyc_status === "approved" ? "Your salary account is being set up." : "Your dedicated account number appears here after verification."}</p>}
          </div>
          <div className="rounded-2xl border border-slate-200 p-4"><h2 className="mb-2 font-semibold">Wallets</h2>{wallets.data?.length ? wallets.data.map((w) => <Link key={w.id} to={`/destinations/wallets/${w.id}`} className="flex justify-between py-1.5 text-sm"><span>{w.name}</span><span>{formatNaira(w.balance)}</span></Link>) : <p className="text-sm text-ink-soft">No wallets yet.</p>}</div>
        </aside>
        <div className="space-y-5">
          <section className="panel space-y-3"><h2 className="font-semibold">Personal details</h2>
            <div className="grid gap-3 sm:grid-cols-2"><Input label="First name" value={f.first_name} onChange={(e) => setF({ ...f, first_name: e.target.value })} /><Input label="Last name" value={f.last_name} onChange={(e) => setF({ ...f, last_name: e.target.value })} />
              <Input label="Email address" value={m?.email ?? ""} disabled /><Input label="Phone Number" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></div>
            <Button loading={save.isPending} onClick={() => save.mutate()}>Save details</Button></section>
          <section className="panel space-y-3"><h2 className="font-semibold">Salary Income Source</h2>
            <Input label="Employer" value={inc.employer} onChange={(e) => setInc({ ...inc, employer: e.target.value })} />
            <div className="grid gap-3 sm:grid-cols-2"><Input label="Monthly Salary Amount (estimate)" value={inc.salary} onChange={(e) => setInc({ ...inc, salary: e.target.value })} placeholder="₦850,000" />
              <Select label="Expected Payday Day of Month" value={inc.payday} onChange={(e) => setInc({ ...inc, payday: e.target.value })} placeholder="Choose a day" options={Array.from({ length: 31 }, (_, i) => ({ value: i + 1, label: ordinal(i + 1) }))} /></div>
            <p className="text-xs text-ink-faint">Your payday is an estimate. It never triggers a split on its own.</p>
            <Button loading={saveInc.isPending} onClick={() => saveInc.mutate()}>Save salary details</Button></section>
          <section className="panel space-y-3"><h2 className="font-semibold">Notifications</h2>
            <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs" role="tablist">{(["push", "sms", "email"] as const).map((k) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded-md px-3 py-1 capitalize ${tab === k ? "bg-white shadow" : ""}`}>{k === "email" ? "Email Notifications" : k === "sms" ? "SMS Alerts" : "Push Notifications"}</button>)}</div>
            <label className="flex items-center justify-between rounded-xl bg-white p-3 text-sm"><span>{tab === "email" ? "Salary received, split results, receipts and failed-transfer alerts by email" : `${tab === "sms" ? "SMS" : "Push"} alerts (coming soon)`}</span>
              <input type="checkbox" role="switch" aria-label={`${tab} notifications`} checked={on(tab)} disabled={tab !== "email"} onChange={(e) => prefs.mutate({ [tab]: e.target.checked })} className="h-5 w-9" /></label>
            <p className="text-xs text-ink-faint">Security and account notices are always sent. Notification settings never change how your money moves.</p></section>
          <section className="panel space-y-3"><h2 className="font-semibold">Security</h2><PasswordCard /></section>
        </div>
      </div>
    </>
  );
}
