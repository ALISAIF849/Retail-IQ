"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MonthlyRevenue } from "@/lib/types";

function formatCurrency(value: number) {
  if (value >= 100_000) return `$${(value / 1000).toFixed(0)}k`;
  return `$${value.toLocaleString()}`;
}

export function RevenueTrendChart({ data }: { data: MonthlyRevenue[] }) {
  const chartData = data.map((d) => ({
    label: `${d.month_name.slice(0, 3)} '${String(d.year).slice(2)}`,
    revenue: d.revenue,
    orders: d.orders,
  }));

  return (
    <div className="card p-6">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-foreground">Revenue Trend</h3>
          <p className="text-sm text-muted">Monthly revenue across the full order history</p>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={280}>
        <AreaChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <defs>
            <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#818cf8" stopOpacity={0.45} />
              <stop offset="100%" stopColor="#818cf8" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#1e2130" vertical={false} />
          <XAxis
            dataKey="label"
            stroke="#8b8fa3"
            fontSize={12}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            stroke="#8b8fa3"
            fontSize={12}
            tickLine={false}
            axisLine={false}
            tickFormatter={formatCurrency}
          />
          <Tooltip
            contentStyle={{ background: "#0d0f18", border: "1px solid #1e2130", borderRadius: 12 }}
            labelStyle={{ color: "#f4f5f7" }}
            formatter={(value, name) => [
              name === "revenue" ? `$${Number(value).toLocaleString()}` : String(value),
              name === "revenue" ? "Revenue" : "Orders",
            ]}
          />
          <Area
            type="monotone"
            dataKey="revenue"
            stroke="#818cf8"
            strokeWidth={2.5}
            fill="url(#revenueFill)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
