# PaySplit

**PaySplit** is a fintech application that automatically routes a user's incoming salary into multiple destinations — savings wallets and external bank transfers — based on rules the user defines, executed automatically every pay cycle.

## 🚀 Live Deployment
*   **Frontend (Vercel):** [https://pay-split-project.vercel.app](https://pay-split-project.vercel.app)
*   **Backend API (Render):** [https://paysplit-project-63sy.onrender.com](https://paysplit-project-63sy.onrender.com)
*   **API Docs (Swagger):** [https://paysplit-project-63sy.onrender.com/docs](https://paysplit-project-63sy.onrender.com/docs)
*   **Database:** Serverless PostgreSQL (Neon)

### Project Demo
A project walkthrough video can be added here when the final public demo is ready.

---

## 🛠️ Technology Stack
*   **Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query, Zustand.
*   **Backend:** FastAPI (Python 3.12), SQLAlchemy (Sync), Pydantic, Alembic.
*   **Database:** PostgreSQL (Neon for production, Docker for local).
*   **Integrations:** Paystack (payments), Dojah (Nigerian BVN/NIN verification), Didit (hosted international identity verification), Brevo (transactional email over HTTPS).
*   **Infrastructure:** Docker Compose (Local), Render (Backend), Vercel (Frontend).

## ✨ Core Features & PRD Alignment
*   **KYC Gate:** Users cannot execute financial disbursements until KYC (BVN/NIN + Liveness) is approved.
*   **Split Engine:** Supports fixed amounts and percentages with priority ordering. Fixed rules that cannot be fully funded are safely skipped.
*   **Double-Entry Ledger:** All money movements are recorded as balanced debit/credit journal entries. Balances are derived, never overwritten.
*   **Idempotency:** Paystack webhook events and beneficiary transfers use stable event identities and transfer references to protect against duplicate processing.
*   **Graceful Failure:** If an external beneficiary transfer fails, the system automatically creates a reversal journal to return funds to the user's salary balance.
*   **Admin Dashboard:** Allows admins to view users and transactions and initiate and reconcile salary pay-in records. Salary credits are recorded only after verified provider confirmation.

---

### Payment Integration Status

PaySplit's active payment-provider integration is Paystack. The provider adapter is selected by the backend provider registry and supports salary-account operations, bank lookup, beneficiary transfers and webhook parsing.

The Paystack webhook endpoint is `/v1/webhooks/paystack` and verifies the `x-paystack-signature` header. Salary credits are recognized from successful `charge.success` events for dedicated NUBAN payments. Beneficiary transfer outcomes are processed from Paystack transfer events. Webhook events are stored, deduplicated and queued for background processing.

The salary-processing workflow includes payment confirmation, transaction recording, ledger updates, automatic wallet allocation and webhook-based processing. Automated tests use deterministic provider fakes; passing those tests does not establish that a live Paystack account, dedicated-account provisioning or real transfers have been verified. BVN/NIN are not stored in full.

Dojah handles Nigerian BVN/NIN identity verification, while Didit provides a hosted international identity-verification flow. Identity approval does not by itself guarantee that a user is eligible for a Paystack salary account; provider and account eligibility must be verified.

Before accepting real customer funds, independently verify Paystack credentials, dedicated-account provisioning, real bank-transfer credits, successful/failed/reversed transfer webhooks, transfer reconciliation, settlement balances, operational monitoring and recovery procedures. **Do not process real customer funds until those checks are independently validated.**

---
## Local Setup & Installation

### Prerequisites
- Python 3.12
- Node.js 22+
- Docker Desktop with Docker Compose
- Paystack, Dojah, Didit and Brevo credentials for the integrations you intend to test

### Environment and services
```bash
cp backend/.env.example backend/.env
# Edit backend/.env and use test credentials for local testing.
# Set PAYSTACK_SECRET_KEY; keep it server-side and never add it to frontend variables.
# PAYSTACK_BASE_URL defaults to https://api.paystack.co.
docker compose up --build -d
```

### Frontend
```bash
cd frontend
cp .env.example .env
npm ci
npm run dev
```

### Backend tests
```bash
cd backend
python -m pip install -r requirements.txt
pytest
```

Never commit real `.env` files or provider secrets. For production, configure secrets in the hosting provider and use separate production credentials only after the payment-provider account is approved.
