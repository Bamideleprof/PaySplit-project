import { useRef } from "react";

export function OtpInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const refs = useRef<(HTMLInputElement | null)[]>([]);
  const set = (i: number, ch: string) => {
    const d = (value.padEnd(6, " ").split(""));
    d[i] = ch || " ";
    onChange(d.join("").replace(/ /g, ""));
    if (ch && i < 5) refs.current[i + 1]?.focus();
  };
  return (
    <div className="flex justify-center gap-2" role="group" aria-label="6-digit code">
      {Array.from({ length: 6 }, (_, i) => (
        <input key={i} ref={(el) => { refs.current[i] = el; }} inputMode="numeric" maxLength={1} aria-label={`Digit ${i + 1}`}
          value={value[i] ?? ""} onChange={(e) => set(i, e.target.value.replace(/\D/g, ""))}
          onKeyDown={(e) => e.key === "Backspace" && !value[i] && i > 0 && refs.current[i - 1]?.focus()}
          onPaste={(e) => { const t = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6); if (t) { e.preventDefault(); onChange(t); } }}
          className="h-12 w-11 rounded-xl border border-slate-200 text-center text-lg font-semibold focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20" />
      ))}
    </div>
  );
}
