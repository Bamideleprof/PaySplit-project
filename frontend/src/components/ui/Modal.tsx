// import { useEffect } from "react";
// import type { ReactNode } from "react";

// export function Modal({ open, onClose, title, subtitle, children, wide }: { open: boolean; onClose: () => void; title: string; subtitle?: string; children: ReactNode; wide?: boolean }) {
//   useEffect(() => {
//     if (!open) return;
//     const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
//     document.addEventListener("keydown", h);
//     return () => document.removeEventListener("keydown", h);
//   }, [open, onClose]);
//   if (!open) return null;
//   return (
//     <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-ink/50 p-4 backdrop-blur-sm" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
//       <div role="dialog" aria-modal="true" aria-label={title} className={`relative my-8 w-full text-ink ${wide ? "max-w-2xl" : "max-w-md"} overflow-hidden rounded-3xl bg-white shadow-2xl`}>
//         <div className="bg-gradient-to-b from-brand-soft to-white px-6 pb-2 pt-6 text-center">
//           <button onClick={onClose} aria-label="Close" className="absolute right-4 top-4 rounded-full p-1.5 text-ink-faint hover:bg-slate-100">✕</button>
//           <h2 className="text-xl font-semibold">{title}</h2>
//           {subtitle && <p className="mt-1 text-sm text-ink-soft">{subtitle}</p>}
//         </div>
//         <div className="px-6 pb-6 pt-3">{children}</div>
//       </div>
//     </div>
//   );
// }



import { useEffect } from "react";
import { createPortal } from "react-dom";
import type { ReactNode } from "react";

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: ReactNode;
  wide?: boolean;
}) {
  useEffect(() => {
    if (!open) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };

    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open, onClose]);

  if (!open) return null;

  return createPortal(
    <div
      className="fixed inset-0 z-[9999] flex items-center justify-center overflow-y-auto bg-ink/50 p-4 backdrop-blur-sm"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`relative my-8 w-full text-ink ${
          wide ? "max-w-2xl" : "max-w-md"
        } overflow-hidden rounded-3xl bg-white shadow-2xl`}
      >
        <div className="bg-gradient-to-b from-brand-soft to-white px-6 pb-2 pt-6 text-center">
          <button
            onClick={onClose}
            aria-label="Close"
            className="absolute right-4 top-4 rounded-full p-1.5 text-ink-faint hover:bg-slate-100"
          >
            ✕
          </button>

          <h2 className="text-xl font-semibold">{title}</h2>

          {subtitle && (
            <p className="mt-1 text-sm text-ink-soft">{subtitle}</p>
          )}
        </div>

        <div className="px-6 pb-6 pt-3">{children}</div>
      </div>
    </div>,
    document.body
  );
}
