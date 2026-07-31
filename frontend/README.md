# frontend/

**Sprint 11 — Dashboard UI**

A Next.js dashboard over the RetailIQ FastAPI backend (`api/`): KPI cards, a monthly revenue trend, revenue by category, store performance, and top products — all real data from the PostgreSQL warehouse, no mock data anywhere.

This is a separate deployable app from `api/` (Python) — a different runtime, deployed as its own Vercel project pointed at this subdirectory. It talks to the backend purely over HTTP (`fetch`, via `lib/api.ts`), the same way any external client would.

## Architecture

```
app/page.tsx (Server Component)
   │
   ├─ fetches all 5 report endpoints in parallel (lib/api.ts)
   │
   ▼
components/
   ├─ KpiCard.tsx            -- revenue / orders / AOV / margin
   ├─ RevenueTrendChart.tsx  -- monthly trend (recharts area chart, "use client")
   ├─ CategoryChart.tsx      -- revenue by category (recharts bar, "use client")
   ├─ StorePerformance.tsx   -- store revenue (custom progress bars, server-rendered)
   └─ TopProductsTable.tsx   -- top products (server-rendered table)
```

Data fetching happens in the Server Component (`app/page.tsx`), not in the browser — the API URL and any future auth token stay server-side, and there's no client-side loading spinner on first paint (`app/loading.tsx` covers the brief window before the async component resolves, per the App Router's route-level Suspense convention). Only the chart components need `"use client"`, since `recharts` renders into the DOM directly.

## Running it locally

Requires the backend running somewhere reachable — either the Docker Compose stack from `docker/DEPLOYMENT.md` (`http://localhost:8000`) or a deployed instance.

```bash
npm install
cp .env.example .env.local   # NEXT_PUBLIC_API_URL — defaults to localhost:8000
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Deploying (Vercel)

This is a **separate Vercel project** from the API — same GitHub repo, different "Root Directory":

1. [vercel.com/new](https://vercel.com/new) → import `ALISAIF849/Retail-IQ` again (Vercel allows multiple projects from one repo).
2. Set **Root Directory** to `frontend`. Vercel auto-detects Next.js — no `vercel.json` needed here.
3. Set the environment variable:
   - `NEXT_PUBLIC_API_URL` = the deployed API's URL (e.g. `https://retail-iq-1b8z-seven.vercel.app`)
4. Deploy.

The backend's CORS policy (`configs/settings.py`'s `cors_allowed_origins`, wired up in `api/main.py`) defaults to allowing any origin, so no backend-side change is needed to point a new frontend deployment at it — see that file's comment for why `"*"` is fine here (header-based JWT auth, not cookies).

## Design notes

- **Dark, data-dense theme** (`app/globals.css`) — Tailwind v4's CSS-based `@theme` config (no `tailwind.config.ts` in this version), custom color tokens, glassmorphism cards.
- **No mock data.** Every number on the page comes from a real report endpoint added in `api/routers/reports.py` alongside this sprint (`revenue-by-category`, `monthly-trend`, `revenue-by-store` — `sales-summary` and `top-products` already existed from Sprint 7).
- **Graceful failure.** If the API is unreachable, `app/page.tsx` catches the fetch failure and renders a plain explanation instead of a Next.js error screen or a half-rendered dashboard.
