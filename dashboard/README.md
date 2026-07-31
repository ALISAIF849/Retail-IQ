# dashboard/

**Sprint 5 — Power BI Dashboards**

A real constraint shaped this sprint: Power BI dashboards live in `.pbix` files, a binary format edited through Power BI Desktop's GUI. Every prior sprint in this project validated its output against a live tool (PostgreSQL, pytest) before calling it done — that wasn't possible here, since I can't operate a GUI application. **How this sprint's output was scoped is documented in full in [`SETUP.md`](SETUP.md)**, including the one part (the outer `.pbip`/`.SemanticModel` project-file scaffold) that's a best effort rather than a verified guarantee, and the guaranteed-safe alternative path if it doesn't open cleanly.

What's real and immediately usable regardless of the file-format question: every DAX formula, every Power Query M script, every relationship, and all six dashboard specs are correct, reasoned-through, standalone artifacts — they don't depend on the TMDL project opening successfully to be worth something.

## Contents

```
dashboard/
├── SETUP.md                          -- how to actually get this running in Desktop (two paths)
├── dax/
│   └── measures_library.dax          -- ~35 DAX measures, organized by category, with rationale
├── power_query/
│   └── source_queries.pq             -- M source queries, one per table, for Get Data > Advanced Editor
├── semantic_model/
│   └── RetailIQ.SemanticModel/       -- TMDL project: tables, relationships, measures (see SETUP.md Path A)
└── dashboards/
    ├── 01_executive_dashboard.md
    ├── 02_sales_dashboard.md
    ├── 03_customer_dashboard.md
    ├── 04_inventory_dashboard.md
    ├── 05_supplier_dashboard.md
    └── 06_finance_dashboard.md
```

## Why the star schema, not Sprint 4's views

`analytics/sql/001_views.sql`'s `vw_sales_detail` (and its `_returns_detail`/`_inventory_detail` siblings) were the right shape for SQL analysts — one flat, pre-joined row per transaction, because SQL has no native concept of a "relationship" a query can lean on. Power BI is different: its VertiPaq engine is built around star schemas specifically, and importing a pre-flattened view is a real anti-pattern there —

- Every dimension attribute gets duplicated onto every fact row, bloating in-memory size for no benefit (VertiPaq's columnar compression works far better on a normalized star than on a wide flattened table with repeated string values).
- It breaks cross-filtering between `fact_sales`, `fact_returns`, and `fact_inventory` through their **shared** dimensions — the entire reason the Sales, Returns, and Inventory numbers on these dashboards can all respond to the same Store/Category/Date slicers is that they're three fact tables related to the *same* `dim_store`/`dim_product`/`dim_date` rows, not three unrelated flat exports.

So the semantic model imports `dim_date`, `dim_customer`, `dim_product`, `dim_store`, `dim_supplier`, `dim_employee`, `fact_sales`, `fact_returns`, and `fact_inventory` **separately**, and lets Power BI's own relationships do the joining — the same star schema Sprint 2 designed, modeled the way each consuming tool actually wants it, not a single one-size-fits-all shape forced onto both SQL and BI.

## The one deliberate exception: `mv_customer_rfm`

Imported as-is (1:1 related to `dim_customer`), not recomputed in DAX. Reproducing `NTILE`-based RFM scoring correctly in native DAX is a genuinely hard problem (nested `RANKX` + manual quintile bucketing, with real edge cases around ties), and RFM segmentation is conceptually meant to be a periodically-refreshed snapshot (Sprint 4 built it as a materialized view specifically because *some staleness is fine* for this metric) — not something that should silently recompute against whatever date range a user happens to have sliced on a report page. Every revenue/margin/order KPI, by contrast, is a live DAX measure over the fact tables, precisely so it *does* respond correctly to slicers. Mixing these two categories up — precomputing something that should be live, or dynamically computing something meant to be a stable snapshot — is the mistake this split avoids.

## What's NOT modeled, and why

- **`dim_employee[manager_employee_key]` self-relationship** — Power BI handles parent-child hierarchies via a `PATH()`-based DAX pattern, which is real complexity for a feature none of the 6 dashboards actually need. If an org-chart visual is ever wanted, `vw_employee_hierarchy` (Sprint 4) already provides a flattened `management_chain` — import that instead of building the hierarchy pattern in DAX.
- **`fact_returns[original_sales_key] → fact_sales[sales_key]`** (fact-to-fact) — none of the 6 dashboards need "which specific sale did this return come from" as a cross-filter; both facts already relate to the same dimensions independently, which is sufficient for every return-rate/refund metric here.

## Dashboards

| Dashboard | Audience | Core question | Spec |
|---|---|---|---|
| Executive | Leadership | Is the business healthy and improving? | [`01_executive_dashboard.md`](dashboards/01_executive_dashboard.md) |
| Sales | Store/sales managers | Which stores, employees, products are driving revenue? | [`02_sales_dashboard.md`](dashboards/02_sales_dashboard.md) |
| Customer | CRM/marketing | Who are our best customers, who's at risk of churning? | [`03_customer_dashboard.md`](dashboards/03_customer_dashboard.md) |
| Inventory | Operations | What's at risk of stocking out? | [`04_inventory_dashboard.md`](dashboards/04_inventory_dashboard.md) |
| Supplier | Procurement | Which suppliers carry the most risk? | [`05_supplier_dashboard.md`](dashboards/05_supplier_dashboard.md) |
| Finance | Finance/accounting | How does gross sales become net revenue? | [`06_finance_dashboard.md`](dashboards/06_finance_dashboard.md) |

Every spec follows the same structure: KPI cards, main visuals (chart type + exact fields), filters/slicers, drill-through target, bookmarks, tooltips, and a layout description — everything needed to build the page without guessing.

## Techniques covered (per the sprint requirement)

| Technique | Where |
|---|---|
| DAX | `dax/measures_library.dax` — ~35 measures: aggregations, time intelligence, ratios, a KPI target pattern, a calculated column (RFM Segment), a disconnected-table waterfall pattern |
| KPI visuals | Executive (`Revenue vs Target`, `Gross Margin % vs Target`) and Finance (same pattern) |
| Drill-through | One per dashboard — see each spec's "Drill-through" section |
| Bookmarks | One navigator group per dashboard (e.g. "This Month"/"This Quarter"/"This Year" on Sales) |
| Tooltips | One report-page tooltip per dashboard, each spec's exact size and contents documented |
| Dynamic filters (slicers) | 2-3 per dashboard, chosen per that audience's actual filtering needs, not a generic copy-pasted set |

## Common mistakes this design avoids

- Importing a pre-joined analytical view into a BI tool built for star schemas.
- Building dashboard KPIs on top of precomputed SQL aggregates that silently stop responding to the report's own date/store/category filters.
- Inventing a fabricated composite "risk score" (Supplier dashboard) instead of showing the two real underlying numbers and letting the visual — a scatter plot — communicate risk honestly.
- A DAX measure using `/` instead of `DIVIDE()`, which crashes the visual instead of showing blank on a zero denominator.
- A "New Customers" measure that requires a direct relationship to the date table that doesn't exist, instead of using `MIN()`/`MAX()` on the filter context correctly.

## Interview questions this sprint prepares you for

1. "Why shouldn't you import a fully denormalized/flattened view into a Power BI star schema model?"
2. "What's `DIVIDE()` for, and why not just use `/`?"
3. "How do you decide whether an aggregation belongs in a materialized view (computed once, in SQL) versus a DAX measure (computed live, per query)?"
4. "Walk me through building a KPI visual — what three things does it need?"
5. "What's a disconnected table in a Power BI model, and give an example of when you'd use one." (`_Measures`, and the Finance dashboard's `Waterfall Stages` table)
