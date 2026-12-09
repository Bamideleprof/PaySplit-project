# PaySplit backend (FastAPI + PostgreSQL)

## Run it (Windows Git Bash / macOS / Linux)
```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash.  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # then edit .env (see below)
alembic upgrade head                 # creates the tables
python ../scripts/seed_admin.py      # creates the admin user
uvicorn app.main:app --reload --port 8000
```
Needs a running PostgreSQL matching `DATABASE_URL` (or `docker compose up -d db` from the repo root).
API docs (OpenAPI): http://localhost:8000/docs . The background job loop runs inside the API process (`WORKER_IN_API=true`).

## Run the tests
```bash
pytest                                                    # SQLite, no setup
TEST_DATABASE_URL=postgresql+psycopg2://... pytest        # against Postgres
```

## .env checklist
| Key | Notes |
|---|---|
| `JWT_SECRET` | Use a long random value. The app refuses to start in production with the default. |
| `PAYSTACK_SECRET_KEY` | **Test** secret key (`sk_test_...`). Needed for salary accounts, bank lookup, payouts. |
| `DOJAH_APP_ID` / `DOJAH_SECRET_KEY` | Nigeria BVN/NIN + selfie (sandbox). |
| `DIDIT_API_KEY` / `DIDIT_WORKFLOW_ID` / `DIDIT_WEBHOOK_SECRET` | International ID + liveness. Webhook URL: `<PUBLIC_API_URL>/v1/webhooks/didit` |
| `RESEND_API_KEY` | Without it (development only) emails are printed in the server log, including the 6-digit codes. |
| `ADMIN_SEED_EMAIL` | Must be a real-looking address. `.test`/`.local` domains are rejected by email validation at registration. |

## Webhooks (need a public URL)
Paystack and Didit must reach your server. Locally use a tunnel (e.g. `cloudflared tunnel --url http://localhost:8000`), then register:
- Paystack dashboard (test mode) > Settings > API Keys & Webhooks: `<public-url>/v1/webhooks/paystack`
- Didit console > API & Webhooks: `<public-url>/v1/webhooks/didit`

## Testing a salary pay-in (no real money)
1. Sign up, verify email, finish KYC (a salary account number appears in your profile menu).
2. Create a wallet / beneficiary and activate a rule.
3. Open Paystack's demo bank (https://demobank.paystackintegrations.com/) and transfer to your salary account number.
4. Paystack sends `charge.success`; PaySplit records the salary and runs the split.

## How the pieces fit
`domain/` pure rules (split engine, money, ledger invariants) > `services/` use cases > `providers/` vendor adapters behind ports
(Paystack payments, Dojah Nigeria KYC, Didit international KYC) > `api/v1/` HTTP. Jobs live in the `jobs` table (`workers/`).
