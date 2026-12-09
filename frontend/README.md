# PaySplit web app (React + TypeScript + Vite)

```bash
cd frontend
cp .env.example .env        # VITE_API_URL=http://localhost:8000/v1
npm install
npm run dev                 # http://localhost:5173
npm test                    # unit tests
npm run build               # type-check + production build into dist/
```
Customer app: `/` (landing, sign up / log in), `/kyc`, `/dashboard`, `/transactions`, `/destinations`, `/rules`, `/splits`, `/settings`.
Admin app: `/admin/login`, `/admin`, `/admin/users`, `/admin/users/:id`, `/admin/settings`.

Money arrives from the API as integer kobo and is only converted to naira for display (`src/utils/money.ts`).
Deploy: any static host (Vercel/Netlify/Render static). Set `VITE_API_URL` to your API's `/v1` URL and add the site URL to the backend's `CORS_ORIGINS` and `FRONTEND_URL`.
Single-page-app note: configure the host to rewrite unknown paths to `index.html`.
