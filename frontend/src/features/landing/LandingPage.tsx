import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { Logo } from "../../components/layout/TopNav";
import { Button } from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import { useAuth } from "../../store/authStore";
import { AuthModal, type AuthMode } from "../auth/AuthModal";

export default function LandingPage() {
  const { token, role } = useAuth();
  const [mode, setMode] = useState<AuthMode | null>(null);
  const [welcome, setWelcome] = useState(false);
  const nav = useNavigate();
  if (token && !welcome) return <Navigate to={role === "admin" ? "/admin" : "/dashboard"} replace />;
  return (
    <div className="min-h-screen bg-gradient-to-br from-[#06121f] via-[#0a2236] to-[#0b3b63] text-white">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5">
        <span className="text-white [&_a]:text-white"><Logo /></span>
        <nav className="hidden gap-8 text-sm text-white/80 sm:flex" aria-label="Site"><a href="#how">About PaySplit</a><a href="#how">Blog</a><a href="#how">Contact</a></nav>
        <div className="flex items-center gap-3">
          <button className="text-sm text-white/80" onClick={() => setMode("login")}>Login →</button>
          <Button onClick={() => setMode("register")}>Get Started →</Button>
        </div>
      </header>
      <main id="main" className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-20 pt-10 lg:grid-cols-2">
        <div>
          <h1 className="text-4xl font-medium leading-tight sm:text-6xl">We automate salary partitions that ignite financial clarity.</h1>
          <p className="mt-5 max-w-md text-white/70">Your salary lands in one dedicated account. PaySplit splits it into wallets and transfers to the people who matter, exactly as you set the rules.</p>
          <div className="mt-8 flex gap-3"><Button onClick={() => setMode("register")}>Get Started →</Button><Button variant="outline" className="!bg-transparent !text-white !border-white/30" onClick={() => setMode("login")}>Login</Button></div>
        </div>
        <div className="rounded-3xl border border-white/10 bg-white/5 p-5 shadow-2xl backdrop-blur" aria-hidden>
          <p className="text-xs text-white/60">Salary account balance</p>
          <p className="font-display text-4xl font-semibold">₦850,000</p>
          <div className="mt-5 space-y-2 text-sm">
            {[["Dec Trip Fund", "₦220,000", "bg-white text-ink"], ["Emergency Buffer", "₦220,000", "bg-brand text-white"], ["Mother's allowance", "₦50,000", "bg-ink text-white ring-1 ring-white/20"]].map(([n, v, c]) => (
              <div key={n} className={`flex justify-between rounded-2xl px-4 py-3 ${c}`}><span>{n}</span><span>{v}</span></div>
            ))}
          </div>
        </div>
      </main>
      <section id="how" className="mx-auto grid max-w-6xl gap-4 px-4 pb-20 sm:grid-cols-3">
        {[["1. Get your salary account", "Verify once. We assign a dedicated account for your employer to pay."], ["2. Set your rules", "Fixed amounts or percentages, ordered by priority, one rule per destination."], ["3. Relax", "When salary lands, every rule runs once and every movement is recorded."]].map(([t, d]) => (
          <div key={t} className="rounded-2xl border border-white/10 bg-white/5 p-5"><h2 className="font-semibold">{t}</h2><p className="mt-1 text-sm text-white/70">{d}</p></div>
        ))}
      </section>
      <AuthModal mode={mode} onMode={setMode} onClose={() => setMode(null)} onVerified={() => { setMode(null); setWelcome(true); }} />
      <Modal open={welcome} onClose={() => { setWelcome(false); nav("/dashboard"); }} title="Welcome to PaySplit 🎉" subtitle="Your email is confirmed. Let's set you up in under 3 minutes.">
        <div className="grid gap-2 text-sm text-ink">
          <div className="rounded-xl border border-slate-200 p-3"><b>Step 1</b> · Profile &amp; identity verification (BVN or NIN + selfie)</div>
          <div className="rounded-xl border border-slate-200 p-3"><b>Step 2</b> · Setup checklist: income, wallets, recipients, rules</div>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-2">
          <Button variant="outline" onClick={() => { setWelcome(false); nav("/dashboard"); }}>Go to Dashboard</Button>
          <Button onClick={() => { setWelcome(false); nav("/kyc"); }}>Continue to KYC</Button>
        </div>
      </Modal>
    </div>
  );
}
