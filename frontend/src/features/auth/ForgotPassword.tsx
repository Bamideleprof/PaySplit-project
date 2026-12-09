import { useState } from "react";
import { forgotPassword, resetPassword } from "../../api/auth";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { toast } from "../../store/toastStore";
import { OtpInput } from "./OtpInput";

export function ForgotPassword({ onDone }: { onDone: () => void }) {
  const [step, setStep] = useState<1 | 2>(1);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, next: () => void) => { setBusy(true); setErr(""); try { await fn(); next(); } catch (x) { setErr(errMsg(x)); } finally { setBusy(false); } };
  return step === 1 ? (
    <div className="space-y-4">
      <Input label="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Enter your email" />
      {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
      <Button className="w-full" loading={busy} onClick={() => run(() => forgotPassword(email), () => setStep(2))}>Send reset code</Button>
    </div>
  ) : (
    <div className="space-y-4">
      <p className="text-center text-sm text-ink-soft">Enter the code we sent to {email} and choose a new password.</p>
      <OtpInput value={code} onChange={setCode} />
      <Input label="New password" type="password" value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="new-password" hint="8+ characters with upper, lower case and a number" />
      {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
      <Button className="w-full" loading={busy} onClick={() => run(() => resetPassword(email, code, pw), () => { toast.ok("Password updated. Sign in with it."); onDone(); })}>Update password</Button>
    </div>
  );
}
