export type Kyc = "not_started" | "in_progress" | "pending_review" | "action_required" | "approved" | "rejected";
export interface SalaryAccount { status: string; account_number: string | null; account_name: string | null; bank_name: string | null }
export interface Me {
  id: number; email: string; first_name: string; last_name: string; role: "user" | "admin"; email_verified: boolean;
  country: string | null; phone: string | null; kyc_status: Kyc; employer: string | null; expected_salary: number | null;
  payday: number | null; notification_prefs: Record<string, boolean>; created_at: string; tier: number; salary_account: SalaryAccount | null;
}
export interface RuleRef { id: number; method: "fixed" | "percent"; value: number; status: string; created_at: string }
export interface Wallet {
  id: number; name: string; category: string; description: string | null; accent_color: string; target_amount: number | null;
  balance: number; total_allocated: number; total_moved_back: number; progress_pct: number | null; created_at: string; rule: RuleRef | null;
}
export interface Beneficiary {
  id: number; name: string; category: string; bank_name: string; narration: string | null; account_number: string; created_at: string; rule: RuleRef | null;
}
export interface Rule {
  id: number; name: string; dest_type: "wallet" | "beneficiary"; wallet_id: number | null; beneficiary_id: number | null; destination: string;
  method: "fixed" | "percent"; value: number; priority: number; status: "draft" | "active" | "paused"; created_at: string; allocated_this_month: number;
}
export interface Txn {
  id: number; reference: string; type: string; status: string; amount: number; direction: "in" | "out"; signed_amount: number;
  description: string; category: string | null; wallet_id: number | null; wallet_name: string | null; beneficiary_id: number | null;
  beneficiary_name: string | null; split_run_id: number | null; provider_reference: string | null; failure_reason: string | null;
  provider_status: string | null; created_at: string; completed_at: string | null;
}
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }
export interface Allocation {
  id: number; rule_name: string; dest_type: string; destination: string; priority: number; requested: number; allocated: number;
  available_before: number; status: string; reason: string | null;
}
export interface Run {
  id: number; reference: string; trigger: string; status: string; salary_amount: number; to_wallets: number; to_beneficiaries: number;
  remaining: number; created_at: string; allocations?: Allocation[]; user?: string;
}
export interface Preview { reference: string; salary_amount: number; remaining: number; allocations: { rule_name: string; destination: string; priority: number; requested: number; allocated: number; status: string }[] }
export interface Dashboard {
  user: { first_name: string; kyc_status: Kyc; country: string | null }; salary_account: SalaryAccount | null; salary_balance: number;
  split_allocation: { amount: number; pct_of_salary: number; rules: number }; total_in_wallets: number; wallet_count: number; target_wallets: number;
  next_expected_date: string | null; fund_status: "received" | "awaited"; unsplit_count: number; latest_run: Run | null;
  cashflow: { month: string; wallets: number; beneficiaries: number }[]; wallets: Wallet[]; recent: Txn[];
  onboarding: { steps: { signup: boolean; kyc: boolean; setup: boolean }; percent: number };
}
export interface KycStatus { status: Kyc; country: string | null; phone: string | null; id_type: string | null; id_masked: string | null; identity_status: string; liveness_status: string }
export interface Notification { id: number; kind: string; title: string; body: string; read: boolean; created_at: string }
export interface Bank { name: string; code: string }
export interface AdminUserRow {
  id: number; name: string; email: string; country: string | null; joined: string; kyc_status: Kyc; salary_account: SalaryAccount | null;
  total_paid: number; payday: number | null; expected_salary: number | null; payin_eligible: boolean; payin_blocked_reason: string | null;
}
export interface SalaryRow { id: number; reference: string; provider_reference: string | null; employee: string; email: string; amount: number; status: string; created_at: string }
