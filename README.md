# PaySplit

**PaySplit** is a fintech application that automatically routes a user's incoming salary into multiple destinations — savings wallets and external bank transfers — based on rules the user defines, executed automatically every pay cycle.

## 🚀 Live Deployment
*   **Frontend (Vercel):** [https://pay-split-project.vercel.app](https://pay-split-project.vercel.app)
*   **Backend API (Render):** [https://paysplit-project-63sy.onrender.com](https://paysplit-project-63sy.onrender.com)
*   **API Docs (Swagger):** [https://paysplit-project-63sy.onrender.com/docs](https://paysplit-project-63sy.onrender.com/docs)
*   **Database:** Serverless PostgreSQL (Neon)

### Project Defense Video Demo
PASTE_YOUR_LINK_HERE: [click here to watch the project demo](https://drive.google.com/file/d/1NxoKNYRHqmwHZVg7O_qB7PojswSZlWwv/view?usp=sharing)

### 🔐 Demo Credentials
To test the Admin functionality, log in at `/admin/login`:
*   **Email:** `admin@paysplit.app`
*   **Password:** `change-me`
---

## 🛠️ Technology Stack
*   **Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query, Zustand.
*   **Backend:** FastAPI (Python 3.12), SQLAlchemy (Sync), Pydantic, Alembic.
*   **Database:** PostgreSQL (Neon for production, Docker for local).
*   **Integrations:** Paystack (Payments), Dojah (Nigerian KYC), Didit (International KYC), Resend (Transactional Email).
*   **Infrastructure:** Docker Compose (Local), Render (Backend), Vercel (Frontend).

## ✨ Core Features & PRD Alignment
*   **KYC Gate:** Users cannot execute financial disbursements until KYC (BVN/NIN + Liveness) is approved.
*   **Split Engine:** Supports fixed amounts and percentages with priority ordering. Fixed rules that cannot be fully funded are safely skipped.
*   **Double-Entry Ledger:** All money movements are recorded as balanced debit/credit journal entries. Balances are derived, never overwritten.
*   **Idempotency:** Paystack webhooks and API transfers use unique idempotency keys to prevent duplicate payouts.
*   **Graceful Failure:** If an external beneficiary transfer fails, the system automatically creates a reversal journal to return funds to the user's salary balance.
*   **Admin Dashboard:** Allows admins to view users, transactions, and trigger simulated salary pay-ins.

---

## 💻 Local Setup & Installation

### 1. Prerequisites
*   Docker Desktop installed and running.
*   Git.

### 2. Environment Variables
Copy the example environment file and fill in your sandbox keys:
```bash
1. `cp backend/.env.example backend/.env` 
2. `docker compose up --build`
3. `cd frontend && cp .env.example .env && npm install && npm run dev`
