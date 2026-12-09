import { useToasts } from "../../store/toastStore";

export function Toasts() {
  const { items, dismiss } = useToasts();
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-80 flex-col gap-2" aria-live="polite">
      {items.map((t) => (
        <button key={t.id} onClick={() => dismiss(t.id)}
          className={`pointer-events-auto rounded-xl px-4 py-3 text-left text-sm shadow-lg ${t.kind === "ok" ? "bg-ink text-white" : "bg-red-600 text-white"}`}>{t.text}</button>
      ))}
    </div>
  );
}
