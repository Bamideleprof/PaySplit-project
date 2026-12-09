import { useState } from "react";
import { register } from "../../api/auth";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";

export function RegisterForm({ onDone, onLogin }: { onDone: (email: string) => void; onLogin: () => void }) {
  const [f, setF] = useState({ first_name: "", last_name: "", email: "", password: "", confirm_password: "" });
  const [err, setErr] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const v: Record<string, string> = {};
    if (!f.first_name.trim()) v.first_name = "Required";
    if (!f.last_name.trim()) v.last_name = "Required";
    if (!/^\S+@\S+\.\S+$/.test(f.email)) v.email = "Enter a valid email address";
    if (!/^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/.test(f.password)) v.password = "8+ characters with an uppercase letter, a lowercase letter and a number";
    if (f.password !== f.confirm_password) v.confirm_password = "Passwords do not match";
    setErr(v);
    if (Object.keys(v).length) return;
    setBusy(true);
    try { await register(f); onDone(f.email); } catch (x) { setErr({ form: errMsg(x) }); } finally { setBusy(false); }
  };
  return (
    <form onSubmit={submit} className="space-y-3" noValidate>
      <div className="grid grid-cols-2 gap-3">
        <Input label="First Name" placeholder="First name" value={f.first_name} onChange={set("first_name")} error={err.first_name} autoComplete="given-name" />
        <Input label="Last Name" placeholder="Last name" value={f.last_name} onChange={set("last_name")} error={err.last_name} autoComplete="family-name" />
      </div>
      <Input label="Email" type="email" placeholder="Enter your email" value={f.email} onChange={set("email")} error={err.email} autoComplete="email" />
      <Input label="Password" type="password" placeholder="Create a password" value={f.password} onChange={set("password")} error={err.password} autoComplete="new-password" />
      <Input label="Confirm password" type="password" placeholder="Repeat your password" value={f.confirm_password} onChange={set("confirm_password")} error={err.confirm_password} autoComplete="new-password" />
      {err.form && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{err.form}</p>}
      <Button type="submit" loading={busy} className="w-full">Confirm</Button>
      <p className="text-center text-xs text-ink-soft">Already have an account? <button type="button" onClick={onLogin} className="text-brand">Sign in</button></p>
    </form>
  );
}
