import { DollarSign, Package, Percent, ShoppingCart } from "lucide-react";
import { api } from "@/lib/api";
import { AskAI } from "@/components/AskAI";
import { Header } from "@/components/Header";
import { KpiCard } from "@/components/KpiCard";
import { RevenueTrendChart } from "@/components/RevenueTrendChart";
import { CategoryChart } from "@/components/CategoryChart";
import { StorePerformance } from "@/components/StorePerformance";
import { TopProductsTable } from "@/components/TopProductsTable";

// A Server Component fetching directly — no client-side loading spinner on
// first paint, and the API's own DATABASE_URL/credentials never reach the
// browser bundle. app/loading.tsx covers the brief window before this
// resolves (route-level Suspense fallback, an App Router convention).
export default async function DashboardPage() {
  let summary, topProducts, byCategory, monthly, byStore;
  try {
    [summary, topProducts, byCategory, monthly, byStore] = await Promise.all([
      api.salesSummary(),
      api.topProducts(6),
      api.revenueByCategory(),
      api.monthlyTrend(),
      api.revenueByStore(),
    ]);
  } catch {
    return (
      <div className="flex flex-1 flex-col">
        <Header />
        <main className="mx-auto flex max-w-7xl flex-1 flex-col items-center justify-center gap-3 px-6 py-24 text-center sm:px-10">
          <h2 className="text-xl font-semibold text-foreground">
            Couldn&apos;t reach the RetailIQ API
          </h2>
          <p className="max-w-md text-sm text-muted">
            Check that <code className="font-mono text-primary-light">NEXT_PUBLIC_API_URL</code>{" "}
            points at a running RetailIQ backend, and that the warehouse schema has been
            bootstrapped (see docs/VERCEL_DEPLOYMENT.md).
          </p>
        </main>
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col">
      <Header />
      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-6 px-6 py-8 sm:px-10">
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard
            label="Total Revenue"
            value={`$${summary.total_revenue.toLocaleString(undefined, { maximumFractionDigits: 0 })}`}
            icon={DollarSign}
            accent="primary"
            hint={`${summary.total_orders.toLocaleString()} orders`}
          />
          <KpiCard
            label="Total Orders"
            value={summary.total_orders.toLocaleString()}
            icon={ShoppingCart}
            accent="accent"
          />
          <KpiCard
            label="Avg. Order Value"
            value={`$${summary.avg_order_value.toLocaleString(undefined, { maximumFractionDigits: 2 })}`}
            icon={Package}
            accent="success"
          />
          <KpiCard
            label="Gross Margin"
            value={`${(summary.gross_margin_pct * 100).toFixed(1)}%`}
            icon={Percent}
            accent="warning"
            hint={`$${summary.total_gross_margin.toLocaleString(undefined, { maximumFractionDigits: 0 })} total`}
          />
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <RevenueTrendChart data={monthly} />
          </div>
          <CategoryChart data={byCategory} />
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <TopProductsTable data={topProducts} />
          <StorePerformance data={byStore} />
        </div>

        <footer className="py-6 text-center text-xs text-muted">
          RetailIQ — an AI-powered enterprise retail intelligence platform. Data served live from
          a PostgreSQL warehouse via FastAPI.
        </footer>
      </main>
      <AskAI />
    </div>
  );
}
