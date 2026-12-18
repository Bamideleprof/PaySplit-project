# PaySplit backend (FastAPI + PostgreSQL)

## Run it (Windows Git Bash / macOS / Linux)
```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash.  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # then edit .env (see below)
alembic upgrade head                 # creates the tables
python scripts/seed_admin.py      # creates the admin user
uvicorn app.main:app --reload --port 8000
```
Needs a running PostgreSQL matching `DATABASE_URL` (or `docker compose up -d db` from the repo root).
API docs (OpenAPI): http://localhost:8000/docs. For a single-process local setup, set `WORKER_IN_API=true`; Docker Compose runs a separate worker service.

## Run the tests
```bash
pytest                                                    # SQLite, no setup
TEST_DATABASE_URL=postgresql+psycopg2://... pytest        # against Postgres
```

## .env checklist
| Key | Notes |
|---|---|
| `JWT_SECRET` | Use a long random value. The app refuses to start in production with the default. |
| `PAYSTACK_SECRET_KEY` | Paystack secret key; use a test key locally and keep it server-side only. |
| `PAYSTACK_BASE_URL` | Paystack API base URL; defaults to `https://api.paystack.co`. |
| `PAYSTACK_PREFERRED_BANK` | Preferred bank value used by the Paystack adapter when creating a dedicated account. |
| `DOJAH_APP_ID` / `DOJAH_SECRET_KEY` | Nigeria BVN/NIN + selfie (sandbox). |
| `DIDIT_API_KEY` / `DIDIT_WORKFLOW_ID` / `DIDIT_WEBHOOK_SECRET` | International ID + liveness. Webhook URL: `<PUBLIC_API_URL>/v1/webhooks/didit` |
| `BREVO_API_KEY` | Brevo Transactional Email API key. Keep it secret. |
| `EMAIL_FROM` | Verified sender address configured in Brevo. |
| `ADMIN_SEED_EMAIL` | Must be a real-looking address. `.test`/`.local` domains are rejected by email validation at registration. |

## Webhooks (need a public URL)
Paystack and Didit must reach your server. Locally use a tunnel (e.g. `cloudflared tunnel --url http://localhost:8000`), then register:
- Paystack Dashboard webhook settings: `<public-url>/v1/webhooks/paystack`. PaySplit verifies the `x-paystack-signature` header using the configured Paystack secret key.
- Didit console > API & Webhooks: `<public-url>/v1/webhooks/didit`.

## Testing a salary pay-in
1. Configure a Paystack test secret key in `backend/.env`.
2. Sign up, verify email and complete the applicable KYC flow.
3. Confirm that the user's salary account has been provisioned successfully by the Paystack integration.
4. Use a Paystack-supported test flow or a controlled test payment to exercise the dedicated-account credit webhook.
5. Confirm that the verified `charge.success` event for channel `dedicated_nuban` is recorded and processed once.

Do not use a fabricated webhook or an unverified manual database update to simulate a successful customer payment. For beneficiary payouts, verify the Paystack test transfer flow and webhook outcome handling with the appropriate test credentials. Live transfers and real customer funds require separate provider approval and operational verification.

## How the pieces fit
`domain/` pure rules (split engine, money, ledger invariants) > `services/` use cases > `providers/` vendor adapters behind ports
(Paystack payments, Dojah Nigeria KYC, Didit hosted international KYC) > `api/v1/` HTTP. Jobs live in the `jobs` table (`workers/`).
