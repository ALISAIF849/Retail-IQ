"use client";

import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CategoryRevenue } from "@/lib/types";

const PALETTE = ["#818cf8", "#22d3ee", "#34d399", "#fbbf24", "#fb7185", "#a78bfa", "#f472b6"];

export function CategoryChart({ data }: { data: CategoryRevenue[] }) {
  const chartData = [...data].sort((a, b) => b.revenue - a.revenue);

  return (
    <div className="card p-6">
      <div className="mb-6">
        <h3 className="text-base font-semibold text-foreground">Revenue by Category</h3>
        <p className="text-sm text-muted">Where the top line is actually coming from</p>
      </div>
      <ResponsiveContainer width="100%" height={280}>
        <BarChart
          data={chartData}
          layout="vertical"
          margin={{ top: 0, right: 24, left: 0, bottom: 0 }}
        >
          <XAxis type="number" hide />
          <YAxis
            type="category"
            dataKey="category"
            stroke="#8b8fa3"
            fontSize={13}
            tickLine={false}
            axisLine={false}
            width={90}
          />
          <Tooltip
            cursor={{ fill: "rgba(255,255,255,0.03)" }}
            contentStyle={{ background: "#0d0f18", border: "1px solid #1e2130", borderRadius: 12 }}
            labelStyle={{ color: "#f4f5f7" }}
            formatter={(value) => [`$${Number(value).toLocaleString()}`, "Revenue"]}
          />
          <Bar dataKey="revenue" radius={[0, 8, 8, 0]} barSize={22}>
            {chartData.map((entry, index) => (
              <Cell key={entry.category} fill={PALETTE[index % PALETTE.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
