import { api } from "./client";
import type { Bank, Beneficiary } from "../types";

export const listBeneficiaries = () => api.get<Beneficiary[]>("/beneficiaries").then((r) => r.data);
export const getBeneficiary = (id: number) => api.get<Beneficiary>(`/beneficiaries/${id}`).then((r) => r.data);
export const listBanks = () => api.get<Bank[]>("/beneficiaries/banks").then((r) => r.data);
export const beneficiaryCategories = () => api.get<string[]>("/beneficiaries/categories").then((r) => r.data);
export const resolveAccount = (account_number: string, bank_code: string) => api.post<{ account_name: string }>("/beneficiaries/resolve", { account_number, bank_code }).then((r) => r.data);
export const createBeneficiary = (b: { bank_code: string; bank_name: string; account_number: string; category: string; narration?: string }) => api.post<Beneficiary>("/beneficiaries", b).then((r) => r.data);
export const deleteBeneficiary = (id: number) => api.delete(`/beneficiaries/${id}`);
