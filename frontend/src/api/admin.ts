import { api } from "./client";
import type { AdminUserRow, Allocation, Me, Run, SalaryRow, Txn, Wallet, Beneficiary, Rule } from "../types";

export interface AdminOverview {
  total_users: number; verified_users: number; unverified_users: number; pending_verification: number; verification_rate: number;
  total_salary_paid: number; paid_employees: number; recent_users: AdminUserRow[]; recent_salary: SalaryRow[];
}
export interface AdminUserDetail {
  user: AdminUserRow & { phone_masked: string | null };
  counts: { wallets: number; beneficiaries: number; active_rules: number; wallet_balance: number };
  transactions: Txn[]; internal_transactions: Txn[]; rules: Rule[]; wallets: Wallet[]; beneficiaries: Beneficiary[]; runs: (Run & { allocations: Allocation[] })[];
  kyc: { check: string; status: string; id_masked?: string | null }[];
}
export interface PayinInfo {
  eligible: boolean; reason: string | null; user: { id: number; name: string };
  account: { account_number: string | null; account_name: string | null; bank_name: string | null } | null;
  rules: { name: string; dest_type: string; method: string; value: number; priority: number }[]; instructions: string;
}
export const getOverview = () => api.get<AdminOverview>("/admin/overview").then((r) => r.data);
export const listUsers = (q?: string, kyc?: string) => api.get<{ items: AdminUserRow[] }>("/admin/users", { params: { q, kyc } }).then((r) => r.data.items);
export const getUserDetail = (id: number) => api.get<AdminUserDetail>(`/admin/users/${id}`).then((r) => r.data);
export const getPayinInfo = (id: number) => api.get<PayinInfo>(`/admin/users/${id}/payin`).then((r) => r.data);
export interface AdminPayin {
  payin_id: number;
  status: "pending" | "review_required" | "ambiguous" | "confirmed" | string;
  amount_kobo: number;
  candidate_provider_reference: string | null;
  provider_reference: string | null;
  transaction_id: number | null;
  confirmed_by: number | null;
  created_at: string;
  confirmed_at: string | null;
  split_status: string | null;
}

export interface StartedPayin {
  payin_id: number;
  status: string;
  amount_kobo: number;
  message: string;
}

export const startPayin = (id: number, amount: number) =>
  api.post<StartedPayin>(`/admin/users/${id}/payin`, { amount }).then((r) => r.data);

export const getPayinStatus = (id: number) =>
  api.get<AdminPayin>(`/admin/payins/${id}`).then((r) => r.data);

export const reconcilePayin = (id: number, transaction_id: number) =>
  api.post(`/admin/payins/${id}/reconcile`, { transaction_id }).then((r) => r.data);
export const salaryTransactions = (q?: string) => api.get<{ items: SalaryRow[] }>("/admin/salary-transactions", { params: { q } }).then((r) => r.data.items);
export const adminMe = () => api.get<Me>("/admin/me").then((r) => r.data);
export const adminUpdate = (b: { first_name?: string; last_name?: string; phone?: string }) => api.patch<Me>("/admin/me", b).then((r) => r.data);

export const authorizeUserTransfer = (userId: number, transactionId: number, authorization_code: string) =>
  api.post(`/admin/users/${userId}/transactions/${transactionId}/authorize-transfer`, { authorization_code }).then((r) => r.data);
