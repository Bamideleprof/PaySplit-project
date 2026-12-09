import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { compactNaira, formatNaira } from "../../utils/money";

export function CashFlowChart({ data }: { data: { month: string; wallets: number; beneficiaries: number }[] }) {
  const empty = data.every((d) => !d.wallets && !d.beneficiaries);
  if (empty) return <p className="grid h-56 place-items-center text-sm text-ink-faint">No allocations yet. Your split cash flow will appear here.</p>;
  return (
    <div className="h-64" role="img" aria-label="Monthly allocations to wallets and beneficiaries">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
          <XAxis dataKey="month" tickLine={false} axisLine={false} fontSize={11} />
          <YAxis tickFormatter={(v) => compactNaira(v)} tickLine={false} axisLine={false} fontSize={11} width={52} />
          <Tooltip formatter={(v: number) => formatNaira(v)} />
          <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="wallets" name="Wallets" fill="#2fa4f5" radius={[6, 6, 0, 0]} />
          <Bar dataKey="beneficiaries" name="Beneficiaries" fill="#0b1b2b" radius={[6, 6, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
