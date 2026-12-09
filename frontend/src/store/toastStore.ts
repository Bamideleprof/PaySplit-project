import { create } from "zustand";

interface T { id: number; kind: "ok" | "err"; text: string }
export const useToasts = create<{ items: T[]; push: (kind: T["kind"], text: string) => void; dismiss: (id: number) => void }>((set) => ({
  items: [],
  push: (kind, text) => {
    const id = Date.now() + Math.random();
    set((s) => ({ items: [...s.items, { id, kind, text }] }));
    setTimeout(() => set((s) => ({ items: s.items.filter((x) => x.id !== id) })), 4500);
  },
  dismiss: (id) => set((s) => ({ items: s.items.filter((x) => x.id !== id) })),
}));
export const toast = { ok: (t: string) => useToasts.getState().push("ok", t), err: (t: string) => useToasts.getState().push("err", t) };
