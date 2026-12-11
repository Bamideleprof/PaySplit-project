import { api } from "./client";

export interface SalaryInfo {
  account: { status: string; account_number: string | null; account_name: string | null; bank_name: string | null } | null;
  balance: number; employer: string | null; expected_salary: number | null; payday: number | null; next_expected_date: string | null; unsplit_count: number;
}
export const getSalary = () => api.get<SalaryInfo>("/salary").then((r) => r.data);
export const saveIncome = (b: { employer?: string | null; monthly_salary?: number | null; payday?: number | null }) => api.put("/salary/income", b).then((r) => r.data);
export const ensureAccount = () => api.post("/salary/account").then((r) => r.data);
