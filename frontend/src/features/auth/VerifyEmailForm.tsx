import { useState } from "react";
import { resendCode, verifyEmail } from "../../api/auth";
import { errMsg } from "../../api/client";
import { Button } from "../../components/ui/Button";
import { toast } from "../../store/toastStore";
import { useAuth } from "../../store/authStore";
import { OtpInput } from "./OtpInput";

export function VerifyEmailForm({ email, onVerified }: { email: string; onVerified: () => void }) {
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const setToken = useAuth((s) => s.setToken);
  const submit = async () => {
    if (code.length !== 6) return setErr("Enter the 6-digit code.");
    setBusy(true); setErr("");
    try { const r = await verifyEmail(email, code); setToken(r.access_token); onVerified(); } catch (x) { setErr(errMsg(x)); } finally { setBusy(false); }
  };
  const resend = async () => { try { await resendCode(email); toast.ok("A new code is on its way."); } catch (x) { toast.err(errMsg(x)); } };
  return (
    <div className="space-y-4">
      <p className="text-center text-sm text-ink-soft">We've sent a code to <b>{email}</b></p>
      <OtpInput value={code} onChange={setCode} />
      {err && <p role="alert" className="text-center text-sm text-red-600">{err}</p>}
      <p className="text-center text-xs text-ink-soft">Didn't get a code? <button className="text-brand underline" onClick={resend}>Click to resend.</button></p>
      <Button onClick={submit} loading={busy} className="w-full">Verify email</Button>
    </div>
  );
}
