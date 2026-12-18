# PaySplit Architecture

## 1. Principles
- **Money**: integer kobo everywhere. No floats. Currency explicit (NGN).
- **Ledger**: double-entry, append-only. Balances are derived from entries, never stored or edited.
- **Provider-agnostic core**: `domain/`, `services/` and the ledger never import a vendor SDK. They call ports in `providers/base.py`. The active Paystack payment adapter and the Dojah/Didit verification adapters sit behind `providers/registry.py`.
- **Backend is the gatekeeper**: KYC, ownership and admin checks live in `api/deps.py`, never only in the UI.
- **Everything retry-safe**: unique references on credits, runs, transfers, webhook events and jobs.

## 2. Stack
React + TypeScript (Vite, Tailwind, TanStack Query, Recharts, Zustand) | FastAPI (sync SQLAlchemy 2) | PostgreSQL | Postgres-backed job queue (`jobs` table, `FOR UPDATE SKIP LOCKED`) | Paystack (active payment integration; live verification pending) | Dojah (Nigeria BVN/NIN identity verification) | Didit (hosted international identity verification + webhook) | Brevo (Transactional Email API over HTTPS) | Sentry (errors).

## 3. Money flow
1. A salary payment is made to the user's Paystack dedicated NUBAN account.
2. `POST /v1/webhooks/paystack`: verify the `x-paystack-signature` header, store the `webhook_events` row with its provider-scoped event identity, enqueue processing and return promptly.
3. A successful `charge.success` event with channel `dedicated_nuban` is handled by the worker. The user must be KYC-approved before the salary credit is recorded.
4. Record the salary credit journal and create one `split_run` per salary transaction.
5. `split_engine` (pure) computes per-rule outcomes. `split_service` applies them.
6. Wallet allocation is an internal ledger journal. Beneficiary payouts reserve funds in payout-clearing, use the transaction's stable provider reference, and are settled or reversed after Paystack transfer outcome confirmation.
7. Notifications (in-app + email) and a receipt are created for successful business events. Remainder stays in the user's salary balance.

## 4. Split semantics (from the PRD)
- Percent rules use the original confirmed salary as the base.
- Order: priority 1 (highest) to 10, ties broken by earlier creation.
- A rule is paid in full or skipped (`skipped_insufficient_funds`), never partial; evaluation continues with the next rule.
- One rule per wallet or beneficiary. No "remainder" rule.
- Run status: `successful`, `partially_completed`, `failed`, `pending`.
- Rounding: percent amount = floor(salary * bp / 10000). Never exceeds available funds.

## 5. Ledger accounts
| Account | Purpose |
|---|---|
| `SYSTEM:PROVIDER_POOL` | Provider-side settlement/clearing account represented in the internal ledger |
| `USER:<id>:SALARY` | A user's salary account |
| `USER:<id>:WALLET:<wid>` | One per wallet |
| `SYSTEM:PAYOUT_CLEARING` | Funds committed to in-flight beneficiary transfers |
| `SYSTEM:FEES` | Provider fees |

Journals (each balanced, debits = credits):
- Salary in: provider clearing account to user salary.
- Wallet allocation: salary to wallet.
- Move back: wallet to salary (ledger only, no provider call).
- Payout start: salary to payout clearing. Success: clearing to provider settlement account. Failure or reversal: clearing back to salary (a new journal, never an edit).

## 6. KYC gate
Statuses: not_started, in_progress, pending_review, action_required, approved, rejected, reverification_required. Only `approved` unlocks: activating rules, receiving salary splits, beneficiary transfers, move-to-salary, run now. Draft config is allowed before approval. BVN/NIN are never stored in full (last 4 digits + provider reference only).

## 7. Jobs
`workers/queue.py` (enqueue, claim), `runner.py` (loop, run with `python -m app.workers.runner`), `tasks.py` (process_salary_credit, execute_transfer, send_email, notify), `scheduler.py` (reconciliation sweep, stuck-transfer retry, "salary awaited" checks). Unique `jobs.unique_key` prevents duplicate queue entries. Notification email jobs are keyed to their notification row; repeatable business events should supply stable notification dedupe keys. External email delivery is at-least-once if a worker crashes after the provider accepts a message but before the job is marked complete.

## 8. Security and ops
JWT access tokens, bcrypt, rate limits on auth/OTP, hashed OTPs with expiry and attempt caps, audit log for sensitive actions, masked PII, secrets in env only, structured JSON logs, Sentry, `/v1/health`, OpenAPI at `/docs`.

## 9. Build order
1. domain (money, split engine, ledger rules) + tests
2. models + migration + ledger_service
3. auth, email OTP, KYC gate
4. wallets, beneficiaries, rules
5. Payment-provider adapter (currently Paystack), webhooks, jobs, split_service, transfers
6. Dojah adapter
7. Frontend (match Figma)
8. Admin app + pay-in
9. Receipts, statements, notifications, reconciliation
10. Deploy early (webhooks need a public URL), then polish

## 10. Folder tree
```
paysplit/
├── .github/
│   └── workflows/
│       └── ci.yml
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   │   └── .gitkeep
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── app/
│   │   ├── api/
│   │   │   ├── v1/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── admin.py
│   │   │   │   ├── auth.py
│   │   │   │   ├── beneficiaries.py
│   │   │   │   ├── health.py
│   │   │   │   ├── kyc.py
│   │   │   │   ├── notifications.py
│   │   │   │   ├── profile.py
│   │   │   │   ├── router.py
│   │   │   │   ├── rules.py
│   │   │   │   ├── salary.py
│   │   │   │   ├── splits.py
│   │   │   │   ├── statements.py
│   │   │   │   ├── transactions.py
│   │   │   │   ├── wallets.py
│   │   │   │   └── webhooks.py
│   │   │   ├── __init__.py
│   │   │   └── deps.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── exceptions.py
│   │   │   ├── logging.py
│   │   │   ├── rate_limiter.py
│   │   │   └── security.py
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   └── session.py
│   │   ├── domain/
│   │   │   ├── __init__.py
│   │   │   ├── ledger_rules.py
│   │   │   ├── money.py
│   │   │   ├── split_engine.py
│   │   │   └── statuses.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── audit_log.py
│   │   │   ├── beneficiary.py
│   │   │   ├── job.py
│   │   │   ├── kyc.py
│   │   │   ├── ledger.py
│   │   │   ├── notification.py
│   │   │   ├── otp.py
│   │   │   ├── rule.py
│   │   │   ├── salary_account.py
│   │   │   ├── split_allocation.py
│   │   │   ├── split_run.py
│   │   │   ├── transaction.py
│   │   │   ├── user.py
│   │   │   ├── wallet.py
│   │   │   └── webhook_event.py
│   │   ├── providers/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── dojah.py
│   │   │   ├── paystack.py
│   │   │   └── registry.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── admin.py
│   │   │   ├── auth.py
│   │   │   ├── beneficiary.py
│   │   │   ├── kyc.py
│   │   │   ├── notification.py
│   │   │   ├── rule.py
│   │   │   ├── salary.py
│   │   │   ├── split.py
│   │   │   ├── transaction.py
│   │   │   ├── user.py
│   │   │   └── wallet.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── audit_service.py
│   │   │   ├── auth_service.py
│   │   │   ├── beneficiary_service.py
│   │   │   ├── email_service.py
│   │   │   ├── kyc_service.py
│   │   │   ├── ledger_service.py
│   │   │   ├── notification_service.py
│   │   │   ├── receipt_service.py
│   │   │   ├── reconciliation_service.py
│   │   │   ├── rule_service.py
│   │   │   ├── salary_service.py
│   │   │   ├── split_service.py
│   │   │   ├── statement_service.py
│   │   │   ├── transfer_service.py
│   │   │   └── wallet_service.py
│   │   ├── workers/
│   │   │   ├── __init__.py
│   │   │   ├── queue.py
│   │   │   ├── runner.py
│   │   │   ├── scheduler.py
│   │   │   └── tasks.py
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   │   ├── integration/
│   │   │   ├── test_admin_access.py
│   │   │   ├── test_auth_flow.py
│   │   │   ├── test_kyc_gate.py
│   │   │   ├── test_rule_validation.py
│   │   │   ├── test_split_run.py
│   │   │   ├── test_transfer_retry.py
│   │   │   └── test_webhook_idempotency.py
│   │   ├── unit/
│   │   │   ├── test_ledger_rules.py
│   │   │   ├── test_money.py
│   │   │   └── test_split_engine.py
│   │   ├── __init__.py
│   │   └── conftest.py
│   ├── .env.example
│   ├── Dockerfile
│   ├── alembic.ini
│   ├── pytest.ini
│   └── requirements.txt
├── docs/
│   ├── ARCHITECTURE.md
│   ├── RUNBOOK.md
│   └── TOOLS.md
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   ├── admin.ts
│   │   │   ├── auth.ts
│   │   │   ├── beneficiaries.ts
│   │   │   ├── client.ts
│   │   │   ├── kyc.ts
│   │   │   ├── notifications.ts
│   │   │   ├── rules.ts
│   │   │   ├── salary.ts
│   │   │   ├── splits.ts
│   │   │   ├── transactions.ts
│   │   │   └── wallets.ts
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   ├── AdminNav.tsx
│   │   │   │   ├── PageHeader.tsx
│   │   │   │   ├── ProfileMenu.tsx
│   │   │   │   └── TopNav.tsx
│   │   │   └── ui/
│   │   │       ├── Button.tsx
│   │   │       ├── DataTable.tsx
│   │   │       ├── EmptyState.tsx
│   │   │       ├── ErrorState.tsx
│   │   │       ├── Input.tsx
│   │   │       ├── Modal.tsx
│   │   │       ├── Select.tsx
│   │   │       ├── Skeleton.tsx
│   │   │       ├── StatCard.tsx
│   │   │       ├── StatusBadge.tsx
│   │   │       └── Toast.tsx
│   │   ├── features/
│   │   │   ├── admin/
│   │   │   │   ├── AdminLoginPage.tsx
│   │   │   │   ├── AdminOverviewPage.tsx
│   │   │   │   ├── AdminSettingsPage.tsx
│   │   │   │   ├── ManageUsersPage.tsx
│   │   │   │   ├── PayInModal.tsx
│   │   │   │   └── UserDetailPage.tsx
│   │   │   ├── auth/
│   │   │   │   ├── AuthModal.tsx
│   │   │   │   ├── ForgotPassword.tsx
│   │   │   │   ├── LoginForm.tsx
│   │   │   │   ├── RegisterForm.tsx
│   │   │   │   └── VerifyEmailForm.tsx
│   │   │   ├── beneficiaries/
│   │   │   │   ├── AddBeneficiaryModal.tsx
│   │   │   │   ├── BeneficiariesTab.tsx
│   │   │   │   └── BeneficiaryDetailPage.tsx
│   │   │   ├── dashboard/
│   │   │   │   ├── CashFlowChart.tsx
│   │   │   │   ├── DashboardPage.tsx
│   │   │   │   ├── RecentActivity.tsx
│   │   │   │   └── SalaryPartitionRing.tsx
│   │   │   ├── kyc/
│   │   │   │   ├── IdentityStep.tsx
│   │   │   │   ├── KycPage.tsx
│   │   │   │   ├── LivenessCamera.tsx
│   │   │   │   └── ProfileBasicsStep.tsx
│   │   │   ├── landing/
│   │   │   │   └── LandingPage.tsx
│   │   │   ├── notifications/
│   │   │   │   └── NotificationsPanel.tsx
│   │   │   ├── onboarding/
│   │   │   │   ├── OnboardingChecklist.tsx
│   │   │   │   ├── SetupWizard.tsx
│   │   │   │   └── WelcomeModal.tsx
│   │   │   ├── rules/
│   │   │   │   ├── AllocationBar.tsx
│   │   │   │   ├── RuleFormModal.tsx
│   │   │   │   ├── RulesPage.tsx
│   │   │   │   └── RunNowModal.tsx
│   │   │   ├── settings/
│   │   │   │   └── SettingsPage.tsx
│   │   │   ├── splits/
│   │   │   │   ├── SplitHistoryPage.tsx
│   │   │   │   └── SplitRunDetail.tsx
│   │   │   ├── transactions/
│   │   │   │   ├── TransactionDetailModal.tsx
│   │   │   │   └── TransactionsPage.tsx
│   │   │   └── wallets/
│   │   │       ├── CreateWalletModal.tsx
│   │   │       ├── MoveToSalaryModal.tsx
│   │   │       ├── WalletCard.tsx
│   │   │       ├── WalletDetailPage.tsx
│   │   │       └── WalletsTab.tsx
│   │   ├── hooks/
│   │   │   ├── useAuth.ts
│   │   │   └── useNotifications.ts
│   │   ├── routes/
│   │   │   ├── AdminRoute.tsx
│   │   │   ├── ProtectedRoute.tsx
│   │   │   └── index.tsx
│   │   ├── store/
│   │   │   └── authStore.ts
│   │   ├── types/
│   │   │   └── index.ts
│   │   ├── utils/
│   │   │   ├── date.ts
│   │   │   ├── masks.ts
│   │   │   └── money.ts
│   │   ├── App.tsx
│   │   ├── index.css
│   │   └── main.tsx
│   ├── tests/
│   │   └── money.test.ts
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── postcss.config.js
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── vite.config.ts
├── backend/
│   └── scripts/
│       └── seed_admin.py
├── scripts/
│   └── dev_tunnel.sh
├── .gitignore
├── README.md
└── docker-compose.yml
```
