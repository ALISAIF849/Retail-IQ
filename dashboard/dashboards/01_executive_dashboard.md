# Executive Dashboard

**Audience:** C-suite / regional leadership. **Question it answers:** "Is the business healthy, and is it improving?" One page, glanceable in under 30 seconds, no more than 2 clicks to any supporting detail.

## KPI cards (top strip)

| KPI | Measure | Notes |
|---|---|---|
| Total Revenue | `[Total Revenue]` | Primary card, largest on the page |
| Revenue vs Target | `[Total Revenue]` / `[Revenue Target (10% YoY Growth)]` | Power BI **KPI visual** — indicator = Total Revenue, target = Revenue Target, trend axis = `dim_date[Date]` (month) |
| Total Orders | `[Total Orders]` | |
| Average Order Value | `[Average Order Value]` | |
| Gross Margin % | `[Gross Margin %]` vs `[Gross Margin % Target]` | Conditional formatting: red if below target |
| Return Rate % | `[Return Rate %]` | Conditional formatting: red above 5% |

## Main visuals

| Visual | Type | Fields | Notes |
|---|---|---|---|
| Revenue trend | Line chart | Axis: `dim_date[Date]` (month); Values: `[Total Revenue]`, `[Revenue PY]` | Two lines — current vs. prior year, the standard executive trend view |
| Revenue by region | Clustered bar chart | Axis: `dim_store[region]`; Values: `[Total Revenue]` | Sorted descending |
| Revenue by channel | Donut chart | Legend: `dim_store[store_type]` (grouped Online vs. Physical in a calculated column, or use store_type directly with 4 slices); Values: `[Total Revenue]` | |
| Top 5 products | Table | `dim_product[product_name]`, `[Total Revenue]`, `[Gross Margin %]` | Top N filter (5) on `[Total Revenue]` |
| Quarterly summary | Matrix | Rows: `dim_date[quarter]`; Values: `[Total Revenue]`, `[Total Orders]`, `[Gross Margin %]` | |

## Filters / slicers (dynamic filters)

- **Year** slicer (`dim_date[year]`) — single-select, defaults to the current year
- **Quarter** slicer (`dim_date[quarter]`) — syncs across the whole page (Format > Sync slicers, applied to every visual on this page)

## Drill-through

- **Target page:** Sales Dashboard
- **From:** the Revenue by Region bar chart
- **Passes:** `dim_store[region]` as the drill-through filter — right-click a region bar > Drill through > Sales Dashboard opens filtered to that region

## Bookmarks

- **"YTD View"** — Year slicer = current year, Quarter slicer = cleared, matrix collapsed to quarter level
- **"Full History View"** — all slicers cleared, matrix expanded
- Both added to a **Bookmark navigator** button group at the top-right of the page

## Tooltips

- **Report-page tooltip** ("Monthly Detail Tooltip", 320×240px): shown when hovering a point on the Revenue trend line chart. Contents: that month's `[Total Revenue]`, `[Revenue MoM %]`, and a mini table of that month's top 3 products by revenue.

## Layout

12-column grid. Row 1: 6 KPI cards. Row 2: Revenue trend (8 cols) + Revenue by channel donut (4 cols). Row 3: Revenue by region (6 cols) + Top 5 products table (6 cols). Row 4: Quarterly summary matrix (full width, collapsible).
