# Customer Dashboard

**Audience:** CRM / marketing / loyalty program owners. **Question it answers:** "Who are our best customers, who's at risk of leaving, and is the customer base growing?"

## KPI cards

| KPI | Measure |
|---|---|
| Total Customers | `[Total Customers]` |
| New Customers (in period) | `[New Customers]` |
| Customers With Orders | `[Customers With Orders]` |
| Customer Lifetime Value (Avg) | `[Customer Lifetime Value (Avg)]` |
| Churned Customers (90d) | `[Churned Customers (90d)]` (conditional formatting: red if rising vs. prior period) |

## Main visuals

| Visual | Type | Fields | Notes |
|---|---|---|---|
| Customers by RFM segment | Bar chart | Axis: `mv_customer_rfm[RFM Segment]`; Values: count of `mv_customer_rfm[customer_key]` | The calculated column from `mv_customer_rfm.tmdl` — Champions / Loyal / New / At Risk / Lost / Needs Attention |
| Frequency vs. monetary | Scatter chart | X: `mv_customer_rfm[frequency]`; Y: `mv_customer_rfm[monetary]`; Size: `mv_customer_rfm[monetary]`; Legend/color: `mv_customer_rfm[recency_score]` | One bubble per customer — the classic RFM visual |
| Top 10 customers | Table | `dim_customer[first_name] & " " & dim_customer[last_name]`, `dim_customer[loyalty_tier]`, `[Total Revenue]`, `[Total Orders]` | Top N = 10 on `[Total Revenue]`; this is the drill-through source |
| Revenue by loyalty tier | Bar chart | Axis: `dim_customer[loyalty_tier]`; Values: `[Total Revenue]` | |
| New vs. returning trend | Line chart | Axis: `dim_date[Date]` (month); Values: `[New Customers]`, `[Customers With Orders]` minus `[New Customers]` (returning, as a second measure) | |
| Customers by geography | Bar chart or filled map | Axis: `dim_customer[state]`; Values: `[Total Customers]` | Filled map needs `dim_customer[state]` recognized as a geography data category |

## Filters / slicers

- **Loyalty tier** slicer (`dim_customer[loyalty_tier]`)
- **RFM Segment** slicer (`mv_customer_rfm[RFM Segment]`)
- **Registration date** range slicer (`dim_customer[registration_date]`)

## Drill-through

- **Target page:** Customer Detail (supporting page: customer info card, their full order history table from `fact_sales`, their RFM scores)
- **From:** the Top 10 Customers table
- **Passes:** `dim_customer[customer_key]`

## Bookmarks

- **"All Customers"** — no filters applied
- **"At Risk Only"** — applies `mv_customer_rfm[RFM Segment] = "At Risk"` as a bookmarked filter, for a marketing team building a win-back campaign list
- Both in a segmented-button navigator at the top of the page

## Tooltips

- **Report-page tooltip** ("Customer Snapshot Tooltip", 280×200px): hovering a point on the Frequency vs. Monetary scatter shows that customer's name, loyalty tier, last order date, and recency in days.

## Layout

Row 1: 5 KPI cards. Row 2: RFM segment bar (4 cols) + Frequency/Monetary scatter (8 cols). Row 3: Top 10 customers table (6 cols) + Revenue by loyalty tier (6 cols). Row 4: New vs. returning trend (6 cols) + Geography (6 cols).
