import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { errMsg } from "../../api/client";
import { listTransactions, type TxnQuery } from "../../api/transactions";
import { DataTable, Pager, type Column } from "../../components/ui/DataTable";
import { StatusBadge } from "../../components/ui/StatusBadge";
import type { Txn } from "../../types";
import { fmtDateTime } from "../../utils/date";
import { formatSigned } from "../../utils/money";
import { TransactionDetailModal } from "./TransactionDetailModal";

const dot = (t: Txn) => (t.type === "salary_in" ? "bg-emerald-500" : t.type === "beneficiary_transfer" ? "bg-red-400" : "bg-brand");

export function TransactionsTable({ query, pager = false, empty }: { query: TxnQuery; pager?: boolean; empty?: { title: string; text?: string } }) {
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<Txn | null>(null);
  const q = useQuery({ queryKey: ["transactions", query, page], queryFn: () => listTransactions({ ...query, page }), refetchInterval: 15000 });
  const cols: Column<Txn>[] = [
    { header: "Reference", cell: (t) => <span className="font-mono text-xs">{t.reference}</span> },
    { header: "Destination", cell: (t) => <span className="flex items-center gap-2"><span className={`h-2 w-2 rounded-full ${dot(t)}`} aria-hidden />{t.description}</span> },
    { header: "Category", cell: (t) => t.category ? <span className="chip">{t.category}</span> : "-" },
    { header: "Date", cell: (t) => <span className="whitespace-nowrap text-xs">{fmtDateTime(t.created_at)}</span> },
    { header: "Status", cell: (t) => <StatusBadge status={t.status} /> },
    { header: "Amount", cell: (t) => <span className={`font-medium ${t.direction === "in" ? "text-emerald-600" : t.type === "beneficiary_transfer" ? "text-red-500" : "text-brand"}`}>{formatSigned(t.signed_amount)}</span>, className: "text-right" },
  ];
  return (
    <>
      <DataTable columns={cols} rows={q.data?.items} rowKey={(t) => t.id} loading={q.isLoading} error={q.isError ? errMsg(q.error) : null} onRetry={() => q.refetch()}
        empty={empty ?? { title: "No transactions yet", text: "Your salary, allocations and transfers will show up here." }} onRowClick={setOpen} />
      {pager && q.data && q.data.total > 0 && <Pager page={page} total={q.data.total} pageSize={q.data.page_size} onPage={setPage} />}
      <TransactionDetailModal txn={open} onClose={() => setOpen(null)} />
    </>
  );
}
