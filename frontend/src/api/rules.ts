import { api } from "./client";
import type { Rule } from "../types";

export interface RuleInput {
  name: string; dest_type: "wallet" | "beneficiary"; wallet_id?: number | null; beneficiary_id?: number | null;
  method: "fixed" | "percent"; value: number; priority: number; status: "draft" | "active" | "paused";
}
export const listRules = () => api.get<Rule[]>("/rules").then((r) => r.data);
export const createRule = (b: RuleInput) => api.post<Rule>("/rules", b).then((r) => r.data);
export const updateRule = (id: number, b: RuleInput) => api.put<Rule>(`/rules/${id}`, b).then((r) => r.data);
export const setRuleStatus = (id: number, status: string) => api.patch<Rule>(`/rules/${id}/status`, { status }).then((r) => r.data);
export const deleteRule = (id: number) => api.delete(`/rules/${id}`);
