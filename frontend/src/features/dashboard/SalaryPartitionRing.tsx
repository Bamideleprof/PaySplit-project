import { formatNaira } from "../../utils/money";

export function SalaryPartitionRing({ wallets, beneficiaries, remaining }: { wallets: number; beneficiaries: number; remaining: number }) {
  const total = wallets + beneficiaries + remaining;
  const r = 60, c = 2 * Math.PI * r;
  const seg = (v: number) => (total ? (v / total) * c : 0);
  const parts = [{ v: remaining, color: "#cbd5e1" }, { v: wallets, color: "#2fa4f5" }, { v: beneficiaries, color: "#0b1b2b" }];
  let offset = 0;
  return (
    <div className="flex flex-col items-center">
      <div className="relative">
        <svg width="170" height="170" viewBox="0 0 170 170" role="img" aria-label={`Salary remaining ${formatNaira(remaining)}`}>
          <circle cx="85" cy="85" r={r} fill="none" stroke="#e2e8f0" strokeWidth="14" />
          {parts.map((p, i) => { const d = seg(p.v); const el = <circle key={i} cx="85" cy="85" r={r} fill="none" stroke={p.color} strokeWidth="14" strokeDasharray={`${d} ${c - d}`} strokeDashoffset={-offset} transform="rotate(-90 85 85)" />; offset += d; return el; })}
        </svg>
        <div className="absolute inset-0 grid place-items-center text-center"><div><p className="text-[10px] text-ink-faint">Salary Remaining</p><p className="font-display text-lg font-semibold">{formatNaira(remaining)}</p></div></div>
      </div>
      <div className="mt-3 grid w-full grid-cols-2 gap-3 text-xs">
        <div className="border-l-2 border-brand pl-2"><p className="font-semibold">{formatNaira(wallets)}</p><p className="text-ink-faint">Wallets</p></div>
        <div className="border-l-2 border-ink pl-2"><p className="font-semibold">{formatNaira(beneficiaries)}</p><p className="text-ink-faint">Beneficiaries</p></div>
      </div>
    </div>
  );
}
