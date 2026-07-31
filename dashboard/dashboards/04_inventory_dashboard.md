# Inventory Dashboard

**Audience:** Operations / warehouse managers. **Question it answers:** "What's at risk of stocking out, and how much capital is tied up in stock right now?"

## KPI cards

| KPI | Measure |
|---|---|
| Total Stock Value | `[Total Stock Value]` |
| Total Stock On Hand | `[Total Stock On Hand]` |
| Products Below Reorder | `[Products Below Reorder]` (conditional formatting: red if > 0) |
| Inventory Turnover Ratio | `[Inventory Turnover Ratio]` |
| Days Of Supply | `[Days Of Supply]` |

## Main visuals

| Visual | Type | Fields | Notes |
|---|---|---|---|
| Low-stock alert list | Table | `dim_product[product_name]`, `dim_store[store_name]`, `fact_inventory[quantity_on_hand]`, `fact_inventory[reorder_level]` | Filtered: `fact_inventory[quantity_on_hand] < fact_inventory[reorder_level]` (visual-level filter); sorted by shortage descending — mirrors `analytics/sql/queries/05_inventory_analysis.sql` Q31 |
| Stock value by category | Bar chart | Axis: `dim_product[category]`; Values: `[Total Stock Value]` | |
| Stock value by store | Bar chart | Axis: `dim_store[store_name]`; Values: `[Total Stock Value]` | Drill-through source |
| Stock on hand by store × category | Matrix | Rows: `dim_store[store_name]`; Columns: `dim_product[category]`; Values: `[Total Stock On Hand]` | Conditional formatting: color scale |
| Below-reorder ratio | Gauge | Value: `[Products Below Reorder]`; Max: `COUNTROWS(dim_product)` | Visual proxy for "% of catalog at risk" |

## Filters / slicers

- **Store** slicer (`dim_store[store_name]`)
- **Category** slicer (`dim_product[category]`)
- **Supplier** slicer (`dim_supplier[supplier_name]`)

## Drill-through

- **Target page:** Product Detail (supporting page: that product's stock across every store, its supplier, its sales velocity)
- **From:** the low-stock alert table (right-click a row)
- **Passes:** `dim_product[product_key]`

## Bookmarks

- **"All Stock"** — no filter
- **"Below Reorder Only"** — applies the low-stock visual-level filter as a page-level bookmark filter, so every visual (not just the alert table) reflects only at-risk products

## Tooltips

- **Report-page tooltip** ("Product Stock Tooltip", 280×200px): hovering a bar in Stock Value by Category shows that category's top supplier by lead time and its total quantity on order.

## Layout

Row 1: 5 KPI cards. Row 2: Low-stock alert table (full width). Row 3: Stock value by category (6 cols) + Stock value by store (6 cols). Row 4: Store × category matrix (8 cols) + Below-reorder gauge (4 cols).
