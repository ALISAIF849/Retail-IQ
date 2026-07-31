import { Store } from "lucide-react";
import type { StoreRevenue } from "@/lib/types";

const REGION_COLORS: Record<string, string> = {
  North: "bg-primary",
  South: "bg-accent",
  East: "bg-success",
  West: "bg-warning",
};

export function StorePerformance({ data }: { data: StoreRevenue[] }) {
  const stores = [...data].sort((a, b) => b.revenue - a.revenue);
  const max = Math.max(...stores.map((s) => s.revenue), 1);

  return (
    <div className="card p-6">
      <div className="mb-6 flex items-center gap-2">
        <Store className="h-4 w-4 text-primary-light" />
        <h3 className="text-base font-semibold text-foreground">Store Performance</h3>
      </div>
      <div className="flex flex-col gap-4">
        {stores.map((store) => (
          <div key={store.store_name} className="flex flex-col gap-1.5">
            <div className="flex items-center justify-between text-sm">
              <div className="flex items-center gap-2">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${REGION_COLORS[store.region] ?? "bg-muted"}`}
                />
                <span className="font-medium text-foreground">{store.store_name}</span>
                <span className="text-xs text-muted">{store.region}</span>
              </div>
              <span className="font-mono text-sm text-muted">
                ${store.revenue.toLocaleString()}
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-border">
              <div
                className={`h-full rounded-full ${REGION_COLORS[store.region] ?? "bg-primary"}`}
                style={{ width: `${(store.revenue / max) * 100}%` }}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
