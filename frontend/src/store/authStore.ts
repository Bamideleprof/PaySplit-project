import { create } from "zustand";

const KEY = "paysplit_token";
const roleOf = (t: string | null): "user" | "admin" | null => {
  if (!t) return null;
  try { return JSON.parse(atob(t.split(".")[1])).role ?? "user"; } catch { return null; }
};
const initial = localStorage.getItem(KEY) ?? sessionStorage.getItem(KEY);

interface AuthState {
  token: string | null; role: "user" | "admin" | null;
  setToken: (t: string, remember?: boolean) => void; logout: () => void;
}

export const useAuth = create<AuthState>((set) => ({
  token: initial, role: roleOf(initial),
  setToken: (t, remember = true) => {
    localStorage.removeItem(KEY); sessionStorage.removeItem(KEY);
    (remember ? localStorage : sessionStorage).setItem(KEY, t);
    set({ token: t, role: roleOf(t) });
  },
  logout: () => { localStorage.removeItem(KEY); sessionStorage.removeItem(KEY); set({ token: null, role: null }); },
}));
