import { create } from "zustand";
import { queryClient } from "../queryClient";
import { roleOfToken, type UserRole } from "../utils/jwt";

const KEY = "paysplit_token";
const initial = localStorage.getItem(KEY) ?? sessionStorage.getItem(KEY);

interface AuthState {
  token: string | null;
  role: UserRole | null;
  setToken: (t: string, remember?: boolean) => void;
  logout: () => void;
}

export const useAuth = create<AuthState>((set) => ({
  token: initial,
  role: roleOfToken(initial),

  setToken: (t, remember = true) => {
    // Remove cached data belonging to the previous session.
    queryClient.clear();

    localStorage.removeItem(KEY);
    sessionStorage.removeItem(KEY);

    (remember ? localStorage : sessionStorage).setItem(KEY, t);

    set({ token: t, role: roleOfToken(t) });
  },

  logout: () => {
    // Prevent another account from seeing this account's cached data.
    queryClient.clear();

    localStorage.removeItem(KEY);
    sessionStorage.removeItem(KEY);

    set({ token: null, role: null });
  },
}));
