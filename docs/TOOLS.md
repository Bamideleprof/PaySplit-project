# Tool choices and why

This is the required tool-choice writeup. Each choice lists what was picked, why, and what was given up.
Items marked **[fill in]** depend on things only you can confirm (your hosting accounts, your demo).

## Languages and frameworks

| Layer | Choice | Why | Trade-off |
|---|---|---|---|
| API | **Python 3.12 + FastAPI** | Typed request/response models (Pydantic) validate every input; OpenAPI docs come for free at `/docs`, which the brief asks for. | Smaller ecosystem for payments than Node, but the provider calls are plain HTTP so it didn't matter. |
| ORM | **SQLAlchemy 2.0 (sync)** | Explicit transactions, row locks (`SELECT ... FOR UPDATE`) and savepoints, all of which the money logic relies on. Sync keeps the job worker and API on one code path. | Async would scale better for I/O-heavy loads. Not needed at this size and it doubles the bug surface. |
| Migrations | **Alembic** | Standard with SQLAlchemy. Baseline migration creates the schema; later changes use autogenerate. | Baseline uses `create_all`, so the first migration isn't a hand-written diff. |
| Web | **React 18 + TypeScript (Vite)** | Type safety on API shapes; Vite gives fast dev and a plain static build that any free host serves. | No SSR. Not needed for an authenticated app. |
| Styling | **Tailwind CSS** | Consistent spacing and colour tokens that match the Figma without a large component library. | Verbose class names. Small shared UI kit (`components/ui`) contains it. |
| Data fetching | **TanStack Query** | Caching, refetching, loading and error states per request, which the brief requires on every screen. | Another concept to learn versus plain `fetch`. |
| State | **Zustand** (auth token, toasts only) | Tiny and enough. Server data lives in TanStack Query, not a global store. | None meaningful. |
| Charts | **Recharts** | Declarative, accessible-enough bar chart for the cash-flow view. | Adds bundle size (~800 kB unminified build warning). Could be code-split later. |

## Data and money

- **PostgreSQL 16.** Money needs transactions, constraints and row locks. Tests also run against a real Postgres, not only SQLite, because SQLite hides locking and savepoint behaviour.
- **Integer kobo everywhere.** No floats are stored or computed. Percentages are integer basis points (1% = 100) and always round down, so a split can never exceed the salary. The frontend converts to naira only for display (`utils/money.ts`).
- **Double-entry ledger, append-only.** Every movement is a balanced journal (debits = credits) of immutable entries. Balances are always derived from entries. Reversals and failures post new journals, never edits. A transfer's money moves through a `PAYOUT_CLEARING` account while it is in flight, so funds are committed (and cannot be allocated twice) before the bank confirms.
- **Core logic has no vendor imports.** `domain/split_engine.py` is a pure function (the 600,000 example is a unit test). `services/` talks to ports in `providers/base.py`, and adapters sit behind a region router.

## Integrations and verification status

| Need | Choice | Why |
|---|---|---|
| Salary account, payouts, bank lookup | **Paystack** | Active payment adapter. Supports salary-account operations, bank lookup, beneficiary transfers and Paystack webhook events. Live account provisioning, credits and transfers still require end-to-end verification with merchant credentials. |
| Nigeria KYC (BVN/NIN + selfie) | **Dojah (sandbox)** | Covers BVN, NIN and a selfie match in one vendor with a free sandbox. |
| International KYC (ID + liveness) | **Didit (hosted flow + signed webhook)** | Free tier, hosted capture page means no camera/ID-document code of our own, HMAC-signed webhook with timestamp for replay protection. |
| Email | **Brevo Transactional Email API** | Sends transactional email over HTTPS. Without API configuration, development logs email activity instead of sending. |
| Errors | **Sentry** (optional, `SENTRY_DSN`) | Free tier, one line to enable. |

Fakes exist only in tests (`tests/conftest.py`): they replace outbound network calls but keep the real signature checks and webhook parsing, so tests exercise our real code.

## Reliability decisions

- **Postgres-backed job queue (not Celery/Redis).** A `jobs` table claimed with `FOR UPDATE SKIP LOCKED`, retries with exponential backoff and a unique key per job. Fewer moving parts and it runs inside the API process, which suits free hosts that do not offer background workers. Trade-off: lower throughput than Redis. A separate worker (`python -m app.workers.runner`) is supported when needed.
- **Idempotency at every boundary.** Webhook events are stored with a unique event id (replays are acknowledged and ignored). A salary payment can start only one split run (unique per salary transaction, so Run Now can't re-split an automatic run). Each beneficiary payout has one fixed provider reference reused on every retry, and an uncertain outcome is checked with the provider before anything is re-sent. "Move to salary" requires an idempotency key.
- **Reconciliation.** A scheduled job re-checks stuck transfers and compares recent successes with the provider, writing mismatches to the audit log instead of silently correcting them.

## Security

- bcrypt password hashing; JWT access tokens; password policy enforced on the server.
- Email codes are hashed, expire, have an attempt cap and a resend limit.
- In-memory rate limits on register, login, OTP, reset and KYC endpoints (single-process; use Redis if you scale to several instances).
- BVN/NIN are never stored in full (last 4 digits and provider reference only). Beneficiary account numbers are masked for admins.
- Every restricted action is checked on the backend (KYC gate, ownership, admin role). Secrets are read only from environment variables.
- Audit log for logins, rule changes, wallet moves, KYC results, admin views and pay-in requests.
- The app refuses to start in production with the default `JWT_SECRET`.

## Testing

- 161 backend tests passed in the latest recorded full-suite run. Coverage includes split rules, ledger invariants, authentication, KYC, Paystack provider behavior and webhook handling, retries, duplicate events, receipts/statements and admin access. Provider fakes prevent the tests from establishing live payment-provider readiness.
- 7 frontend tests passed in the latest recorded run, and the production build completed successfully.

## Hosting **[fill in]**

Not deployed from this package. Suggested free stack: API on Render or Railway, Postgres on Neon or Supabase, web on Vercel or Netlify. Free-tier limits change, so confirm them before committing. Record your final URLs here: API `[fill in]`, web `[fill in]`.
Webhook URLs to register once deployed: `<api-url>/v1/webhooks/paystack` and `<api-url>/v1/webhooks/didit`.

## Known gaps (stated honestly)

- Admin pay-in requests do not create money. A salary credit is recorded only after the backend receives and verifies the corresponding Paystack payment webhook.
- The BVN texted-code step in the Figma is not built. Nigerian identity verification uses Dojah; international identity verification uses Didit's hosted flow. Eligibility for a Paystack salary account must be confirmed separately and should not be inferred from KYC approval alone.
- Push and SMS notifications are not implemented (email and in-app are). Transaction emails are queued after successful business-state changes; pending requests and rejected validation attempts are not reported as completed transactions.
- Live Paystack payment flows have not been established by the automated tests. Verify Paystack, Dojah and Didit integrations against their appropriate sandbox/test environments with merchant credentials before production use.
- Account closure and data export (scope section 6) are not implemented.
