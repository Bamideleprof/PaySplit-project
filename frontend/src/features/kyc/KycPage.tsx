import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { getKyc, saveProfile, startHostedSession, submitIdentity, submitLiveness } from "../../api/kyc";
import { errMsg } from "../../api/client";
import { PageHeader } from "../../components/layout/PageHeader";
import { Button } from "../../components/ui/Button";
import { Input } from "../../components/ui/Input";
import { Modal } from "../../components/ui/Modal";
import { Select } from "../../components/ui/Select";
import { Skeleton } from "../../components/ui/Skeleton";
import { LivenessCamera } from "./LivenessCamera";

const COUNTRIES = ["Nigeria", "Ghana", "Kenya", "United Kingdom", "United States", "Canada"];
const STEPS = ["Profile Basics", "Identity Verification", "Biometrics Liveness"];

export default function KycPage() {
  const [searchParams] = useSearchParams();
  const hostedReturn = searchParams.get("provider") === "hosted";
  const q = useQuery({
    queryKey: ["kyc"],
    queryFn: getKyc,
    refetchInterval: (query) =>
      hostedReturn && ["in_progress", "pending_review"].includes(query.state.data?.status ?? "")
        ? 5000
        : false,
  });
  const qc = useQueryClient();
  const nav = useNavigate();
  const [step, setStep] = useState(0);
  const [country, setCountry] = useState("Nigeria");
  const [phone, setPhone] = useState("");
  const [idType, setIdType] = useState<"bvn" | "nin">("bvn");
  const [idNumber, setIdNumber] = useState(""); // kept in memory only, never stored or logged
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [approved, setApproved] = useState(false);

  useEffect(() => {
    if (!q.data) return;
    if (q.data.country) setCountry(q.data.country);
    if (q.data.status === "approved") setApproved(true);
    else if (q.data.identity_status === "verified") setStep(2);
    else if (q.data.phone) setStep(1);
  }, [q.data]);

  const run = async (fn: () => Promise<unknown>, next?: () => void) => {
    setErr(""); setBusy(true);
    try { await fn(); await qc.invalidateQueries({ queryKey: ["kyc"] }); await qc.invalidateQueries({ queryKey: ["me"] }); next?.(); } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  };

  if (q.isLoading) return <div className="space-y-3 py-10"><Skeleton className="h-8 w-48" /><Skeleton className="h-64" /></div>;
  const pending = q.data?.status === "pending_review";
  return (
    <>
      <PageHeader title="Complete KYC" crumbs={[{ label: "Dashboard", to: "/dashboard" }, { label: "Onboarding" }]} />
      <div className="card grid gap-4 p-4 md:grid-cols-[260px_1fr]">
        <aside className="rounded-2xl bg-gradient-to-b from-brand-soft to-white p-6">
          <ol className="space-y-4">
            {STEPS.map((s, i) => (
              <li key={s} className={`flex items-center gap-3 text-sm ${i === step ? "font-medium text-brand" : "text-ink-soft"}`}>
                <span className={`grid h-6 w-6 place-items-center rounded-full text-xs text-white ${i < step || approved ? "bg-ink" : i === step ? "bg-brand" : "bg-slate-300"}`}>{i < step || approved ? "✓" : i + 1}</span>{s}
              </li>
            ))}
          </ol>
          <p className="mt-8 text-xs text-ink-soft">We'll use your number for verification and messages about your account.</p>
        </aside>
        <section className="rounded-2xl border border-slate-100 p-6">
          <div className="mb-4 flex justify-between text-xs"><button disabled={step === 0} onClick={() => setStep(step - 1)} className="text-ink-soft disabled:opacity-40">‹ Previous</button><button onClick={() => nav("/dashboard")} className="text-brand">Skip step ›</button></div>
          {pending && <p className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800">Your verification is pending review. We'll email you as soon as it's done.</p>}
          {step === 0 && (
            <div className="space-y-4">
              <div><h2 className="text-xl font-semibold">Profile Basics</h2><p className="text-sm text-ink-soft">Select your operating region and default currency for salary processing.</p></div>
              <Select label="Country" value={country} onChange={(e) => setCountry(e.target.value)} options={COUNTRIES.map((c) => ({ value: c, label: c }))} />
              <Input label="Mobile Phone Number" inputMode="tel" placeholder="803 456 7890" value={phone} onChange={(e) => setPhone(e.target.value)} hint={country === "Nigeria" ? "+234 is added for you" : "Include your country code"} />
              {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
              <Button className="w-full" loading={busy} onClick={() => run(() => saveProfile(country, phone), () => setStep(1))}>Continue</Button>
            </div>
          )}
          {step === 1 && (
            <div className="space-y-4">
              <div><h2 className="text-xl font-semibold">{country === "Nigeria" ? "Nigeria Identity Verification" : "International Identity Verification"}</h2><p className="text-sm text-ink-soft">Your verification method is selected automatically based on your country.</p></div>
              {country !== "Nigeria" ? (
                <div className="space-y-3">
                  <p className="text-sm text-ink-soft">
                    You'll continue on our verification partner's secure page to scan your ID document and take a selfie.
                    Return here afterwards to check your verification status.
                  </p>

                  {hostedReturn && q.data?.status === "in_progress" && (
                    <p className="rounded-xl bg-sky-50 p-3 text-sm text-sky-800">
                      Your verification has been submitted and is being processed. This page checks for updates automatically.
                    </p>
                  )}

                  {hostedReturn && q.data?.status === "pending_review" && (
                    <p className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800">
                      Your documents have been received and are pending review. We'll update this page when the provider responds.
                    </p>
                  )}

                  {(q.data?.status === "action_required" || q.data?.status === "rejected") && (
                    <p role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-800">
                      Your verification needs attention. You can start a new verification session.
                    </p>
                  )}

                  {err && <p role="alert" className="text-sm text-red-600">{err}</p>}

                  <Button
                    className="w-full"
                    loading={busy}
                    onClick={() => run(async () => {
                      const r = await startHostedSession();
                      window.location.href = r.url;
                    })}
                  >
                    {q.data?.status === "action_required" || q.data?.status === "rejected"
                      ? "Try verification again"
                      : "Continue to verification"}
                  </Button>
                </div>
              ) : (
                <>
                  <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs" role="tablist">
                    {(["bvn", "nin"] as const).map((t) => (
                      <button
                        key={t}
                        type="button"
                        role="tab"
                        aria-selected={idType === t}
                        onClick={() => { setIdType(t); setIdNumber(""); }}
                        className={`rounded-md px-3 py-1 ${idType === t ? "bg-white shadow" : ""}`}
                      >
                        {t === "bvn" ? "Bank Verification Number (BVN)" : "National ID (NIN)"}
                      </button>
                    ))}
                  </div>

                  <Input
                    label={idType.toUpperCase()}
                    inputMode="numeric"
                    maxLength={11}
                    placeholder="e.g. 22234918239"
                    value={idNumber}
                    onChange={(e) => setIdNumber(e.target.value.replace(/\D/g, ""))}
                    hint={idType === "bvn"
                      ? "Dial *565*0# on your registered mobile number to check your BVN. Your BVN or NIN is sent securely to Dojah for identity verification. PaySplit never stores the full number."
                      : "Your BVN or NIN is sent securely to Dojah for identity verification. PaySplit never stores the full number."}
                  />

                  {err && <p role="alert" className="text-sm text-red-600">{err}</p>}

                  <Button
                    className="w-full"
                    loading={busy}
                    onClick={() => run(() => submitIdentity(idType, idNumber), () => setStep(2))}
                  >
                    Verify {idType.toUpperCase()}
                  </Button>
                </>
              )}
            </div>
          )}
          {step === 2 && (
            <div className="space-y-3">
              <div><h2 className="text-xl font-semibold">Selfie Verification</h2><p className="text-sm text-ink-soft">Take a selfie or upload a clear JPEG or PNG photo of your face.</p></div>
              <Input label={`Re-enter your ${q.data?.id_type?.toUpperCase() ?? "ID"} to match your selfie`} inputMode="numeric" maxLength={11} value={idNumber} onChange={(e) => setIdNumber(e.target.value.replace(/\D/g, ""))} hint="Your BVN or NIN is sent securely to Dojah for identity verification. PaySplit never stores the full number." />
              {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
              {idNumber.length === 11 && <LivenessCamera busy={busy} onCapture={(b64) => run(async () => { const r = await submitLiveness(idNumber, b64); if (r.status === "approved") setApproved(true); })} />}
            </div>
          )}
        </section>
      </div>
      <Modal open={approved} onClose={() => nav("/dashboard")} title="Identity Approved" subtitle="Your identity verification has been approved by the provider.">
        <Button className="w-full" onClick={() => nav("/dashboard?setup=1")}>Continue to Setup Checklist</Button>
      </Modal>
    </>
  );
}
