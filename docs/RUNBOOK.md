# PaySplit Operations Runbook

This runbook provides step-by-step instructions for deploying, maintaining, and troubleshooting the PaySplit application in production.

## 1. Infrastructure Overview
*   **Frontend:** Vercel (Auto-deploys from `main` branch).
*   **Backend API & Worker:** Render (Auto-deploys from `main` branch).
*   **Database:** Neon Serverless PostgreSQL.
*   **Job Queue:** Postgres-backed `jobs` table (no Redis required).

---

## 1A. Production readiness gate

The active payment integration is Paystack. The backend provider registry selects Paystack by default. Do not accept real customer funds until all of the following have been completed and verified with the production provider account:

- Paystack production secret credentials are configured outside source control and are not exposed to the frontend.
- Dedicated salary-account provisioning and a real bank-transfer credit are verified end to end.
- Successful, failed and reversed Paystack outcomes are verified end to end; duplicate delivery and replay handling are tested with controlled repeated webhook deliveries.
- Beneficiary transfer initiation, outcome verification and reconciliation are verified end to end.
- Ledger balances and provider settlements reconcile against real provider records.
- A tested database backup and restore procedure exists.
- Email delivery, queue retries and failed-job monitoring are verified in production.

A green Render deployment or a successful sandbox test does not establish payment
production readiness.

## 2. Deployment Steps
Deployments are automated via GitHub. When you push to the `main` branch, both Render and Vercel will trigger a new build.

### Backend (Render)
1.  Push changes to GitHub (`git push origin main`).
2.  Render will automatically build the Docker image and run `alembic upgrade head` to apply any new database migrations.
3.  Monitor the deployment logs in the Render Dashboard. Once it says "Live," the API is updated.

### Frontend (Vercel)
1.  Push changes to GitHub.
2.  Vercel will automatically build the Vite app.
3.  Monitor the Vercel Dashboard for the "Ready" status.

### Manual Rollback
If a deployment breaks production:
*   **Render:** Go to the Deploys tab, find the last known good deployment, and click **Rollback**.
*   **Vercel:** Go to Deployments, find the last working build, click the three dots, and select **Promote to Production**.

---

## 3. Webhook URL Setup
If you need to re-provision a new backend URL, you must update the webhook endpoints in the provider dashboards.

*   **Paystack (payments):**
    *   URL: `https://paysplit-project-63sy.onrender.com/v1/webhooks/paystack`
    *   Configure the endpoint in the Paystack Dashboard webhook settings. PaySplit verifies the `x-paystack-signature` header.
*   **Didit (hosted identity verification):**
    *   URL: `https://paysplit-project-63sy.onrender.com/v1/webhooks/didit`
    *   Location: Didit Dashboard → Settings → Webhooks.

---

## 4. Reconcile & Job Queue Management
PaySplit uses a Postgres-backed queue. If the app seems stuck or webhooks aren't processing, check the `jobs` table.

### Check for stuck jobs
Connect to the Neon Database via SQL Editor and run:
```sql
SELECT id, type, status, attempts, last_error 
FROM jobs 
WHERE status IN ('queued', 'failed') 
ORDER BY id DESC;