import { useNavigate } from "react-router-dom";
import { Button } from "../../components/ui/Button";
import type { Dashboard } from "../../types";

export function OnboardingChecklist({ data, onSetup }: { data: Dashboard["onboarding"]; onSetup: () => void }) {
  const nav = useNavigate();
  const items = [
    { key: "signup", title: "Signup Account", text: "Create your PaySplit account", done: data.steps.signup, go: () => undefined },
    { key: "kyc", title: "Complete KYC", text: "Verify using a government-issued ID", done: data.steps.kyc, go: () => nav("/kyc") },
    { key: "setup", title: "Setup Checklist", text: "Add salary source and set your first rule", done: data.steps.setup, go: onSetup },
  ];
  return (
    <section aria-label="Account setup" className="card flex flex-wrap items-center gap-4 p-4">
      <div className="relative grid h-14 w-14 place-items-center rounded-full" style={{ background: `conic-gradient(#2fa4f5 ${data.percent * 3.6}deg, #e2e8f0 0)` }}><span className="grid h-11 w-11 place-items-center rounded-full bg-white text-xs font-semibold">{data.percent}%</span></div>
      <div className="min-w-48 flex-1"><h2 className="font-semibold">Complete your account setup</h2><p className="text-xs text-ink-soft">Verify your account to upgrade to Tier 2, unlock splitting and get a dedicated account number.</p></div>
      <ul className="grid flex-[2] gap-2 sm:grid-cols-3">
        {items.map((i) => (
          <li key={i.key} className="rounded-xl border border-slate-200 p-3 text-sm"><p className="font-medium">{i.title}</p><p className="text-xs text-ink-faint">{i.text}</p>
            {i.done ? <span className="mt-2 inline-block rounded-md bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700">Done</span> : <Button className="mt-2 !px-3 !py-1 !text-xs" onClick={i.go} disabled={i.key === "setup" && !data.steps.kyc} title={i.key === "setup" && !data.steps.kyc ? "Complete KYC first" : undefined}>Start</Button>}
          </li>))}
      </ul>
    </section>
  );
}
