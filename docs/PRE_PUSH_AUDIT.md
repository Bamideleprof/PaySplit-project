# PaySplit pre-push audit

This audit was performed against the uploaded `paysplit-review.zip` snapshot.
It is a source-code review and local test pass, not a live production certification.

## Changes made in this review

### Transaction and account notifications
- Salary-credit emails now include the provider reference and use a stable transaction-level notification dedupe key.
- Successful, failed and reversed beneficiary transfers use stable transaction-level dedupe keys.
- Wallet-to-salary movements now send email alerts by default instead of creating only an in-app notification.
- Split completion/partial/failure notices use a split-run/status dedupe key.
- Salary-account assignment notices are deduplicated by the provider assignment event, while a later, separate provisioning attempt can still send a new account-ready notice.
- OTP email jobs now use the OTP row ID as their queue idempotency key.
- Each notification email job is keyed to its notification row so the same notification cannot enqueue duplicate jobs.
- User-controlled names and notification bodies are HTML-escaped before being placed in email markup.
- Production startup now fails fast if Brevo API credentials or a verified sender address are missing.

Email delivery is still an at-least-once external operation: if Brevo accepts a message and the worker crashes before marking the job complete, a retry can result in a duplicate email. The queue cannot guarantee exactly-once delivery without provider-side idempotency support.

### Admin, reporting and documentation
- Admin paid-employee counts now include only users with successful salary-credit transactions; added admin authorization and metric regression tests.
- Statement PDF user-name and period text is escaped before ReportLab paragraph rendering.
- Removed the unsafe public demo admin credentials from the README and blanked the example admin seed credentials.
- Corrected the admin seed script path in the backend setup instructions.
- Removed stale Resend/Mailtrap wording from the example environment file.
- Updated the notification settings label so it does not promise email receipts that the app does not currently attach.
- Added a frontend CI job for `npm ci`, frontend tests and production build.
- Added `DIRECT_DATABASE_URL` documentation for migration operations using managed PostgreSQL.
- Added a PostgreSQL backup helper and database backup/restore runbook.

No database migration was added because these changes use existing columns and tables.

## Validation performed

- All backend Python source files compile successfully.
- Backend suite: **156 passed** using temporary test-only compatibility shims because this review runtime did not have the project's pinned `bcrypt` and `python-jose` packages installed. Those shims were not included in the project. This is not a substitute for rerunning tests with the real dependencies.
- Frontend installation/build was not run: the review runtime was offline and `npm ci --offline` could not retrieve a package not present in its cache. The new GitHub Actions frontend job will run with the real package registry.
- No live database, provider, Render service, Vercel deployment, or production webhook was accessed or changed.

## Outstanding release blockers / decisions

1. **Live payment readiness:** Paystack dedicated-account provisioning, real bank-transfer credit confirmation, beneficiary transfers and webhook outcomes still need end-to-end sandbox and production verification before accepting customer funds.
2. **Provider environments:** verify Paystack production, Dojah production and Didit production settings separately from their sandbox/test credentials. Do not promote test credentials to production.
3. **Live email:** verify the Render `BREVO_API_KEY`, verified `EMAIL_FROM`, `APP_ENV=production`, and that either `WORKER_IN_API=true` or a separately deployed worker is actually running. Then test registration, credit, debit, failed transfer and reversal notifications using dedicated test accounts.
4. **Database recovery:** set `PG_DUMP_URL`, create a backup, and successfully restore it into a separate test database before a production migration. This audit did not connect to the production database.
5. **Frontend:** run `npm ci`, `npm test`, and `npm run build` with the real dependencies before merge.
6. **Operational scaling:** the current rate limiter is in-process memory. It is not shared across multiple API instances; use a shared store before scaling horizontally.
7. **Admin scope:** the current admin interface supports overview, user inspection, salary pay-in test flow, audit viewing and admin profile/security settings. It does not provide manual KYC adjudication, user suspension, failed-job management or reconciliation controls. Those workflows need explicit product and authorization rules before implementation.

## Before pushing

Run the commands in the root README and backend README, review `git diff`, confirm the production environment variables in the hosting dashboard, and take a verified database backup. Do not commit `.env` files, backups, provider secrets, or customer data.
