import { Trophy } from "lucide-react";
import type { TopProduct } from "@/lib/types";

const CATEGORY_STYLES: Record<string, string> = {
  Electronics: "bg-primary/15 text-primary-light",
  Footwear: "bg-accent/15 text-accent",
  Apparel: "bg-success/15 text-success",
  Home: "bg-warning/15 text-warning",
  Toys: "bg-danger/15 text-danger",
  Beauty: "bg-purple-400/15 text-purple-300",
};

export function TopProductsTable({ data }: { data: TopProduct[] }) {
  return (
    <div className="card p-6">
      <div className="mb-6 flex items-center gap-2">
        <Trophy className="h-4 w-4 text-warning" />
        <h3 className="text-base font-semibold text-foreground">Top Products</h3>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs tracking-wide text-muted uppercase">
              <th className="pb-3 pr-4 font-medium">#</th>
              <th className="pb-3 pr-4 font-medium">Product</th>
              <th className="pb-3 pr-4 font-medium">Category</th>
              <th className="pb-3 pr-4 text-right font-medium">Units</th>
              <th className="pb-3 text-right font-medium">Revenue</th>
            </tr>
          </thead>
          <tbody>
            {data.map((product, index) => (
              <tr
                key={product.product_id}
                className="border-b border-border/60 last:border-0 hover:bg-surface-hover"
              >
                <td className="py-3 pr-4 font-mono text-muted">{index + 1}</td>
                <td className="py-3 pr-4 font-medium text-foreground">{product.product_name}</td>
                <td className="py-3 pr-4">
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-medium ${
                      CATEGORY_STYLES[product.category] ?? "bg-muted/15 text-muted"
                    }`}
                  >
                    {product.category}
                  </span>
                </td>
                <td className="py-3 pr-4 text-right text-muted">{product.units_sold}</td>
                <td className="py-3 text-right font-mono font-medium text-foreground">
                  ${product.revenue.toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
