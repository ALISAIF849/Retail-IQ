# Sales Dashboard

**Audience:** Sales/store managers. **Question it answers:** "Which stores, employees, and products are driving (or missing) revenue right now?"

## KPI cards

| KPI | Measure |
|---|---|
| Total Revenue | `[Total Revenue]` |
| Total Orders | `[Total Orders]` |
| Average Order Value | `[Average Order Value]` |
| Total Units Sold | `[Total Units Sold]` |
| Revenue MoM % | `[Revenue MoM %]` (conditional formatting: green if positive) |

## Main visuals

| Visual | Type | Fields | Notes |
|---|---|---|---|
| Revenue trend | Line + column combo | Axis: `dim_date[Date]` (day or month, per drill); Column: `[Total Units Sold]`; Line: `[Total Revenue]`, `[Revenue Rolling 3-Month Avg]` | Set to drill down Year > Quarter > Month > Day via the axis hierarchy |
| Revenue by store | Clustered bar chart | Axis: `dim_store[store_name]`; Values: `[Total Revenue]` | Sorted descending; this is the drill-through source (see below) |
| Top employees | Bar chart | Axis: `dim_employee[first_name] & " " & dim_employee[last_name]`; Values: `[Total Revenue]` | Top N = 10 |
| Revenue by category × month | Matrix | Rows: `dim_product[category]`; Columns: `dim_date[month_name]`; Values: `[Total Revenue]` | Conditional formatting: data bars |
| Payment method mix | Stacked bar (100%) | Axis: `dim_date[month_name]`; Legend: `fact_sales[payment_method]`; Values: `[Total Revenue]` | |

## Filters / slicers

- **Date range** slicer (between, on `dim_date[Date]`)
- **Region** slicer (`dim_store[region]`)
- **Category** slicer (`dim_product[category]`)
- All three set to **Sync slicers** across every visual on the page except the trend chart's own axis hierarchy

## Drill-through

- **Target page:** Store Detail (a supporting page, not in the main 6 — built the same way as the others, scoped to one store: KPI cards + top products table + top employee, all filtered by `dim_store[store_key]`)
- **From:** the Revenue by Store bar chart
- **Passes:** `dim_store[store_key]`

## Bookmarks

- **"This Month"** / **"This Quarter"** / **"This Year"** — three bookmarks, each setting the Date range slicer to the corresponding relative period, grouped in a segmented-button navigator
- **"Reset Filters"** — clears all three slicers

## Tooltips

- **Report-page tooltip** ("Store Snapshot Tooltip", 280×200px): hovering a bar in Revenue by Store shows that store's top 3 products and its top employee by revenue, without leaving the page.

## Layout

Row 1: 5 KPI cards. Row 2: Revenue trend (full width, 300px tall). Row 3: Revenue by store (6 cols) + Top employees (6 cols). Row 4: Category × month matrix (8 cols) + Payment method mix (4 cols).
