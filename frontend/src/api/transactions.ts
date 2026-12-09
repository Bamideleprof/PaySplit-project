import { api } from "./client";
import type { Dashboard, Page, Txn } from "../types";

export interface TxnQuery { group?: string; status?: string; wallet_id?: number; beneficiary_id?: number; date_from?: string; date_to?: string; q?: string; page?: number; page_size?: number }
export const listTransactions = (p: TxnQuery) => api.get<Page<Txn>>("/transactions", { params: p }).then((r) => r.data);
export const getTransaction = (id: number) => api.get<Txn>(`/transactions/${id}`).then((r) => r.data);
export const getDashboard = () => api.get<Dashboard>("/dashboard").then((r) => r.data);
