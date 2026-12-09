import { forwardRef, useId } from "react";
import type { InputHTMLAttributes } from "react";

interface Props extends InputHTMLAttributes<HTMLInputElement> { label?: string; error?: string; hint?: string }

export const Input = forwardRef<HTMLInputElement, Props>(({ label, error, hint, className = "", id, ...rest }, ref) => {
  const auto = useId();
  const fid = id ?? auto;
  return (
    <div className={className}>
      {label && <label htmlFor={fid} className="label">{label}</label>}
      <input ref={ref} id={fid} aria-invalid={!!error} aria-describedby={error ? `${fid}-e` : undefined} className={`field ${error ? "border-red-400" : ""}`} {...rest} />
      {hint && !error && <p className="mt-1 text-xs text-ink-faint">{hint}</p>}
      {error && <p id={`${fid}-e`} role="alert" className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
});
