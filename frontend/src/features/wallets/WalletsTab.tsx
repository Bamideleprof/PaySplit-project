import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { errMsg } from "../../api/client";
import { listWallets } from "../../api/wallets";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorState } from "../../components/ui/ErrorState";
import { Skeleton } from "../../components/ui/Skeleton";
import { TransactionsTable } from "../transactions/TransactionsTable";
import { CreateWalletModal } from "./CreateWalletModal";
import { WalletCard } from "./WalletCard";
import { RuleFormModal } from "../rules/RuleFormModal";

export function WalletsTab({ createOpen, setCreateOpen }: { createOpen: boolean; setCreateOpen: (b: boolean) => void }) {
  const q = useQuery({ queryKey: ["wallets"], queryFn: listWallets });
  const [filter, setFilter] = useState("wallet");
  const [ruleFor, setRuleFor] = useState<number | null>(null);
  return (
    <div className="space-y-4">
      {q.isLoading && <div className="grid gap-4 md:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-36" />)}</div>}
      {q.isError && <ErrorState message={errMsg(q.error)} onRetry={() => q.refetch()} />}
      {q.data && !q.data.length && <div className="card"><EmptyState title="No wallets yet" text="Wallets are internal pockets for rent, savings, emergencies and more. Your salary can flow into them automatically." action={<Button onClick={() => setCreateOpen(true)}>+ Create Wallet</Button>} /></div>}
      {!!q.data?.length && <div className="grid gap-4 md:grid-cols-3">{q.data.map((w) => <WalletCard key={w.id} w={w} />)}</div>}
      <div className="panel">
        <div className="flex items-center justify-between px-2 pb-2"><h2 className="font-semibold">All Wallet Activity</h2>
          <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs">{[["wallet", "All"], ["wallet_in", "Money in"], ["wallet_out", "Money out"]].map(([k, l]) => <button key={k} onClick={() => setFilter(k)} className={`rounded-md px-3 py-1 ${filter === k ? "bg-white shadow" : ""}`}>{l}</button>)}</div>
        </div>
        <div className="rounded-xl bg-white"><TransactionsTable key={filter} pager query={{ group: filter }} empty={{ title: "No wallet activity yet", text: "Allocations appear here after your next salary is split." }} /></div>
      </div>
      <CreateWalletModal open={createOpen} onClose={() => setCreateOpen(false)} onDone={(w, rule) => rule && setRuleFor(w.id)} />
      {ruleFor && <RuleFormModal open onClose={() => setRuleFor(null)} walletId={ruleFor} onDone={() => undefined} />}
    </div>
  );
}
