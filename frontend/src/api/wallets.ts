import { api } from "./client";
import type { Wallet, Txn } from "../types";

export interface WalletInput { name: string; category: string; target_amount?: number | null; description?: string; accent_color: string }
export const listWallets = () => api.get<Wallet[]>("/wallets").then((r) => r.data);
export const getWallet = (id: number) => api.get<Wallet>(`/wallets/${id}`).then((r) => r.data);
export const walletCategories = () => api.get<string[]>("/wallets/categories").then((r) => r.data);
export const createWallet = (b: WalletInput) => api.post<Wallet>("/wallets", b).then((r) => r.data);
export const updateWallet = (id: number, b: WalletInput) => api.put<Wallet>(`/wallets/${id}`, b).then((r) => r.data);
export const deleteWallet = (id: number) => api.delete(`/wallets/${id}`);
export const moveToSalary = (id: number, amount: number, key: string) => api.post<Txn>(`/wallets/${id}/move-to-salary`, { amount }, { headers: { "Idempotency-Key": key } }).then((r) => r.data);
