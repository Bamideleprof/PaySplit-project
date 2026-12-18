
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { listNotifications, markRead, readAll } from "../../api/notifications";
import { fmtDateTime } from "../../utils/date";
import { EmptyState } from "../../components/ui/EmptyState";

export function NotificationsPanel({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();

  const q = useQuery({
    queryKey: ["notifications"],
    queryFn: listNotifications,
    refetchInterval: 20000,
  });

  const mark = useMutation({
    mutationFn: markRead,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const markAll = useMutation({
    mutationFn: readAll,
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  return (
    <div
      role="dialog"
      aria-label="Notifications"
      className="absolute right-0 top-12 z-40 w-80 rounded-2xl border border-slate-200 bg-white p-3 shadow-xl"
    >
      <div className="mb-2 flex items-center justify-between px-1">
        <div>
          <p className="font-medium">Notifications</p>
          <p className="text-xs text-ink-soft">
            {q.data?.unread ?? 0} unread
          </p>
        </div>

        <div className="flex gap-2 text-xs">
          <button
            className="text-brand disabled:cursor-not-allowed disabled:opacity-50"
            onClick={() => markAll.mutate()}
            disabled={!q.data?.unread || markAll.isPending}
          >
            Mark all read
          </button>

          <button aria-label="Close" onClick={onClose}>
            ✕
          </button>
        </div>
      </div>

      <ul className="max-h-80 space-y-1 overflow-y-auto">
        {q.data?.items.map((n) => (
          <li
            key={n.id}
            className={`rounded-xl p-2 text-sm ${
              n.read ? "" : "bg-brand-soft"
            }`}
          >
            <p className="font-medium">{n.title}</p>

            <p className="text-xs text-ink-soft">{n.body}</p>

            <div className="mt-1 flex items-center justify-between">
              <p className="text-[11px] text-ink-faint">
                {fmtDateTime(n.created_at)}
              </p>

              {!n.read && (
                <button
                  className="text-xs font-medium text-brand disabled:opacity-50"
                  onClick={() => mark.mutate(n.id)}
                  disabled={mark.isPending}
                >
                  Mark read
                </button>
              )}
            </div>
          </li>
        ))}

        {q.data && !q.data.items.length && (
          <EmptyState title="You're all caught up" />
        )}
      </ul>
    </div>
  );
}
