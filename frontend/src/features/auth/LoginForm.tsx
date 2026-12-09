import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../../api/auth";
import { errCode, errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { useAuth } from "../../store/authStore";

export function LoginForm({ onNeedVerify, onForgot, onRegister, admin, doLogin = login }: {
  onNeedVerify?: (email: string) => void; onForgot?: () => void; onRegister?: () => void; admin?: boolean;
  doLogin?: (e: string, p: string) => Promise<{ access_token: string }>;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const setToken = useAuth((s) => s.setToken);
  const nav = useNavigate();

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      const r = await doLogin(email, password);
      setToken(r.access_token, remember);
      nav(admin ? "/admin" : "/dashboard");
    } catch (err) {
      if (errCode(err) === "email_not_verified" && onNeedVerify) onNeedVerify(email);
      else setError(errMsg(err));
    } finally { setBusy(false); }
  };
  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <Input label="Email" type="email" autoComplete="email" placeholder="Enter your email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <div className="relative">
        <Input label="Password" type={show ? "text" : "password"} autoComplete="current-password" placeholder="••••••••" value={password} onChange={(e) => setPassword(e.target.value)} required />
        <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide password" : "Show password"} className="absolute bottom-2.5 right-3 text-xs text-ink-faint">{show ? "Hide" : "Show"}</button>
      </div>
      <div className="flex items-center justify-between text-xs">
        <label className="flex items-center gap-2"><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Remember for 30 days</label>
        {onForgot && <button type="button" onClick={onForgot} className="text-brand">Forgot password</button>}
      </div>
      {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      <Button type="submit" loading={busy} className="w-full">Confirm</Button>
      {onRegister && <p className="text-center text-xs text-ink-soft">Don't have an account? <button type="button" onClick={onRegister} className="text-brand">Create One</button></p>}
    </form>
  );
}
