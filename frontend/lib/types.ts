// Mirrors api/schemas/report.py and api/schemas/product.py exactly — keep
// these in sync with the backend; there's no shared codegen between the
// two (a FastAPI monorepo would use openapi-typescript for this, but for a
// single dashboard page the manual mirror is simpler than the tooling).

export interface SalesSummary {
  total_orders: number;
  total_revenue: number;
  avg_order_value: number;
  total_gross_margin: number;
  gross_margin_pct: number;
}

export interface TopProduct {
  product_id: string;
  product_name: string;
  category: string;
  units_sold: number;
  revenue: number;
}

export interface CategoryRevenue {
  category: string;
  units_sold: number;
  revenue: number;
}

export interface MonthlyRevenue {
  year: number;
  month_num: number;
  month_name: string;
  orders: number;
  revenue: number;
}

export interface StoreRevenue {
  store_name: string;
  region: string;
  revenue: number;
}

export interface Product {
  product_key: number;
  product_id: string;
  sku: string;
  product_name: string;
  category: string;
  subcategory: string | null;
  brand: string | null;
  unit_price: number;
  unit_cost: number;
  is_active: boolean;
}

// Mirrors api/schemas/assistant.py.
export interface AssistantAskResponse {
  question: string;
  sql: string;
  result: Record<string, unknown>[];
  insight: string;
}
