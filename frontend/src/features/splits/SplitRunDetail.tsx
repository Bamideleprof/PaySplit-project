import { useQuery } from "@tanstack/react-query";
import { getRun } from "../../api/splits";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { formatNaira } from "../../utils/money";

export function SplitRunDetail({ id }: { id: number }) {
  const q = useQuery({ queryKey: ["run", id], queryFn: () => getRun(id), refetchInterval: (s) => (s.state.data?.status === "pending" ? 4000 : false) });
  if (q.isLoading) return <Skeleton className="m-3 h-20" />;
  return (
    <div className="overflow-x-auto bg-slate-50 p-3">
      <table className="w-full text-left text-xs"><thead><tr className="text-ink-faint"><th className="py-1">Rule</th><th>Destination</th><th>Priority</th><th className="text-right">Requested</th><th className="text-right">Actual</th><th className="pl-4">Status</th></tr></thead>
        <tbody>{q.data?.allocations?.map((a) => (
          <tr key={a.id} className="border-t border-slate-200"><td className="py-1.5">{a.rule_name}</td><td>{a.destination}</td><td>{a.priority}</td><td className="text-right">{formatNaira(a.requested)}</td><td className="text-right">{formatNaira(a.allocated)}</td>
            <td className="pl-4"><StatusBadge status={a.status} />{a.reason && <span className="ml-2 text-ink-soft">{a.reason}{a.status === "skipped" && ` (needed ${formatNaira(a.requested)}, had ${formatNaira(a.available_before)})`}</span>}</td></tr>))}</tbody></table>
    </div>
  );
}
