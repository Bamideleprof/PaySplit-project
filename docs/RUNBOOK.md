# PaySplit Operations Runbook

This runbook provides step-by-step instructions for deploying, maintaining, and troubleshooting the PaySplit application in production.

## 1. Infrastructure Overview
*   **Frontend:** Vercel (Auto-deploys from `main` branch).
*   **Backend API & Worker:** Render (Auto-deploys from `main` branch).
*   **Database:** Neon Serverless PostgreSQL.
*   **Job Queue:** Postgres-backed `jobs` table (no Redis required).

---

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

*   **Paystack:** 
    *   URL: `https://https://paysplit-project-63sy.onrender.com/v1/webhooks/paystack`
    *   Location: Paystack Dashboard → Settings → API Keys & Webhooks.
*   **Dojah (Nigerian KYC):**
    *   URL: `https://https://paysplit-project-63sy.onrender.com/v1/webhooks/dojah`
    *   Location: Dojah Dashboard → Settings → Webhooks.
*   **Didit (International KYC):**
    *   URL: `https://https://paysplit-project-63sy.onrender.com/v1/webhooks/didit`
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