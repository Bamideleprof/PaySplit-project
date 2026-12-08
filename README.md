# PaySplit

Salary splitter: salary lands in a dedicated virtual account, then PaySplit splits it into
wallets and beneficiary transfers by user-defined rules. See `docs/ARCHITECTURE.md`.

## Run locally
1. `cp backend/.env.example backend/.env` and fill in sandbox keys
2. `docker compose up --build`
3. `cd frontend && cp .env.example .env && npm install && npm run dev`
