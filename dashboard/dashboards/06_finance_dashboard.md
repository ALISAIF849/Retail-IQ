# Finance Dashboard

**Audience:** Finance / accounting. **Question it answers:** "How does gross sales actually turn into net revenue, and where does margin get lost?" This is the one dashboard where the DAX decomposition (Gross Sales → Discounts → Net Sales → Tax → Invoiced → Refunds → Net Revenue) matters as much as any single number.

## KPI cards

| KPI | Measure |
|---|---|
| Gross Sales | `[Gross Sales]` |
| Net Sales | `[Net Sales]` |
| Total Tax Collected | `[Total Tax Collected]` |
| Total Invoiced Amount | `[Total Invoiced Amount]` |
| Net Revenue After Returns | `[Net Revenue After Returns]` |
| Gross Margin % vs. Target | `[Gross Margin %]` / `[Gross Margin % Target]` | KPI visual, same pattern as the Executive dashboard |

## Main visuals

| Visual | Type | Fields | Notes |
|---|---|---|---|
| Revenue waterfall | Waterfall chart | Category: a disconnected table of stage names (`{"Gross Sales", "− Discounts", "= Net Sales", "+ Tax", "= Total Invoiced", "− Refunds", "= Net Revenue"}`); Value: a SWITCH measure mapping each stage name to the corresponding measure | The signature visual of this dashboard — makes the full decomposition legible in one shape instead of 7 separate cards |
| Revenue vs. COGS vs. margin | Line + column combo | Axis: `dim_date[Date]` (month); Column: `[Total Revenue]`, `[Cost Of Goods Sold]`; Line: `[Gross Margin %]` (secondary axis) | |
| Tax collected by region | Bar chart | Axis: `dim_store[region]`; Values: `[Total Tax Collected]` | Useful for tax reporting/reconciliation by jurisdiction |
| Monthly P&L summary | Table | `dim_date[month_name]`, `[Gross Sales]`, `[Total Discounts]`, `[Net Sales]`, `[Total Tax Collected]`, `[Total Refunded]`, `[Net Revenue After Returns]`, `[Cost Of Goods Sold]`, `[Gross Margin %]` | The full decomposition, one row per month — this is the drill-through source |

## Filters / slicers

- **Fiscal Year** slicer (`dim_date[fiscal_year]`) — not calendar year; matches the Apr–Mar fiscal calendar defined in `database/sql/002_create_dim_tables.sql`
- **Fiscal Quarter** slicer (`dim_date[fiscal_quarter]`)

## Drill-through

- **Target page:** Sales Dashboard
- **From:** the Monthly P&L Summary table (right-click a month row)
- **Passes:** `dim_date[month_num]` and `dim_date[year]`

## Bookmarks

- **"Fiscal Year View"** — slicers set to `dim_date[fiscal_year]`/`dim_date[fiscal_quarter]`, table sorted/grouped by fiscal period
- **"Calendar Year View"** — same page, slicers switched to `dim_date[year]`/`dim_date[quarter]` instead — both bookmarked so finance can toggle between the two ways the same numbers get reported without rebuilding the page

## Tooltips

- **Report-page tooltip** ("Stage Detail Tooltip", 260×160px): hovering a bar in the waterfall shows the exact dollar amount and the % change from the previous stage.

## Layout

Row 1: 6 KPI cards. Row 2: Revenue waterfall (full width, 320px tall — this is the dashboard's centerpiece). Row 3: Revenue vs. COGS vs. margin (7 cols) + Tax by region (5 cols). Row 4: Monthly P&L summary table (full width).
