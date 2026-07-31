# Supplier Dashboard

**Audience:** Procurement team. **Question it answers:** "Which suppliers carry the most stockout risk, and how much stock value depends on each of them?"

## KPI cards

| KPI | Measure |
|---|---|
| Total Suppliers | `[Total Suppliers]` |
| Avg Supplier Lead Time (Days) | `[Avg Supplier Lead Time (Days)]` |
| Products Below Reorder | `[Products Below Reorder]` (filtered to the selected supplier via the model relationship) |
| Total Stock Value | `[Total Stock Value]` (filtered to the selected supplier) |

## Main visuals

| Visual | Type | Fields | Notes |
|---|---|---|---|
| Supplier summary | Table | `dim_supplier[supplier_name]`, `dim_supplier[lead_time_days]`, `[Total Stock Value]`, `[Products Below Reorder]` | Drill-through source |
| Stock value by supplier | Bar chart | Axis: `dim_supplier[supplier_name]`; Values: `[Total Stock Value]` | Sorted descending |
| Lead time vs. risk | Scatter chart | X: `dim_supplier[lead_time_days]`; Y: `[Products Below Reorder]`; Size: `[Total Stock Value]` | Deliberately two raw axes, not a single composite "risk score" — see `analytics/README.md`'s note on not inventing an ungrounded index; the same principle applies here. A supplier in the top-right quadrant (long lead time, many below-reorder products) is the one procurement should call first — visually obvious without a fabricated number. |
| Products supplied | Bar chart | Axis: `dim_supplier[supplier_name]`; Values: `DISTINCTCOUNT(fact_inventory[product_key])` | |

## Filters / slicers

- **Region** slicer (`dim_store[region]`, filtering suppliers indirectly through which stores carry their stock)
- **Category** slicer (`dim_product[category]`)

## Drill-through

- **Target page:** Supplier Detail (supporting page: every product this supplier provides, current stock levels per store, reorder status)
- **From:** the Supplier Summary table
- **Passes:** `dim_supplier[supplier_key]`

## Bookmarks

- **"All Suppliers"** — no filter
- **"High Risk"** — visual-level filter on the scatter chart's underlying data: `lead_time_days >= 10 AND [Products Below Reorder] >= 1`, bookmarked as a saved view (a defensible, stated threshold — not a hidden scoring formula)

## Tooltips

- **Report-page tooltip** ("Supplier Contact Tooltip", 260×180px): hovering a supplier's bar shows `contact_name`, `email`, `phone` — procurement's next action is usually "call them," so the contact details are one hover away.

## Layout

Row 1: 4 KPI cards. Row 2: Supplier summary table (full width). Row 3: Stock value by supplier (6 cols) + Lead time vs. risk scatter (6 cols). Row 4: Products supplied (full width).
