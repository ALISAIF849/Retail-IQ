import type {
  AssistantAskResponse,
  CategoryRevenue,
  MonthlyRevenue,
  Product,
  SalesSummary,
  StoreRevenue,
  TopProduct,
} from "./types";

// Falls back to localhost so `npm run dev` works out of the box against
// the Docker Compose API (Sprint 9) without requiring .env.local — see
// frontend/README.md. The real deployment always sets NEXT_PUBLIC_API_URL
// explicitly (Vercel project settings) rather than relying on this default.
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const API_PREFIX = `${API_URL}/api/v1`;

async function getJSON<T>(path: string): Promise<T> {
  const res = await fetch(`${API_PREFIX}${path}`, {
    // Dashboard data is aggregated warehouse data, not per-request user
    // state — a short revalidation window keeps the page fast without
    // serving stale numbers for long after the underlying data changes.
    next: { revalidate: 60 },
  });
  if (!res.ok) {
    throw new Error(`${path} -> ${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  salesSummary: () => getJSON<SalesSummary>("/reports/sales-summary"),
  topProducts: (limit = 8) => getJSON<TopProduct[]>(`/reports/top-products?limit=${limit}`),
  revenueByCategory: () => getJSON<CategoryRevenue[]>("/reports/revenue-by-category"),
  monthlyTrend: () => getJSON<MonthlyRevenue[]>("/reports/monthly-trend"),
  revenueByStore: () => getJSON<StoreRevenue[]>("/reports/revenue-by-store"),
  products: (limit = 20) => getJSON<Product[]>(`/products?limit=${limit}`),
};

// Called from the client (AskAI is interactive), so it skips getJSON's
// server-only revalidate cache — a question/answer isn't cacheable data.
export async function askAssistant(question: string): Promise<AssistantAskResponse> {
  const res = await fetch(`${API_PREFIX}/assistant/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<AssistantAskResponse>;
}
