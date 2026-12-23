# Power BI Setup Guide

## Quick start (validated against Power BI Desktop 2.160, Dec 2026)

The project now opens and loads real data — the "unverified" caveats below describe its original state and are kept for history.

1. Start the warehouse: `docker compose up -d postgres` (Postgres on `localhost:5433`).
2. Open [`semantic_model/RetailIQ.pbip`](semantic_model/RetailIQ.pbip) in Power BI Desktop.
3. Click **Refresh**. First time only: choose **Database** auth and enter `POSTGRES_USER` / `POSTGRES_PASSWORD` from `.env`, click **OK** on the unencrypted-connection prompt (local Postgres has no TLS), and **Run** on the native-query prompt for `mv_customer_rfm`.

The report has four pages: Executive, Sales, Customers, Inventory & Returns.

What had to be fixed to get here (all found by actually opening it): `//` comments are not valid TMDL; the `Parameters` query group was never declared; `dim_employee -> dim_store` made the `fact_sales -> dim_store` path ambiguous (now inactive); the Postgres navigator needs `[Schema=..., Item=...]` in one lookup; materialized views are not listed by the connector (`mv_customer_rfm` uses `Value.NativeQuery`); and the stock measures summed every daily snapshot instead of the latest one. If the RFM segments look incomplete, refresh the views first: `CALL retailiq.sp_refresh_all_materialized_views();`

---

Honest starting point: I (the AI building this repo) cannot operate the Power BI Desktop GUI, and could not open or test any of the files in `semantic_model/` myself. Everything in this sprint was written the way SQL/Python was in every prior sprint — reasoned through carefully and internally consistent — but this is the first sprint's output that has **not** been validated against the real tool. Treat `semantic_model/` as a well-informed best effort, not a guarantee. Two paths forward, in order of how much of that risk they carry.

## Path A — try opening the project directly (lowest effort, unverified)

1. In Power BI Desktop: **File > Options and settings > Options > Preview features** > enable **"Power BI Project (.pbip) save option"**. Restart Desktop.
2. Open `dashboard/semantic_model/RetailIQ.SemanticModel/` with **Tabular Editor 3** (free — [tabulareditor.com](https://tabulareditor.com)), which has native "Open Folder" support for TMDL and is the tool this format was actually designed to be authored/edited in outside Desktop. Connect it to a new blank Power BI Desktop model (Desktop > External Tools ribbon > Tabular Editor, once a blank model exists) and use Tabular Editor's "Import from folder" or copy the TMDL content in.
3. If it opens: verify against `dax/measures_library.dax` — every measure should produce the same result whether you're reading it from the `.tmdl` files or the standalone reference. If a measure is missing or a relationship looks wrong, that's the signal something in the hand-authored TMDL didn't survive — fall back to Path B for that piece.

**Most likely failure points**, if this doesn't open cleanly on the first try: `definition.pbism`'s `version` field or `.platform`'s schema URL being tied to a specific Desktop build I couldn't check against, since those two files change occasionally between Power BI Desktop releases.

## Path B — rebuild via Desktop's own UI (guaranteed to work, ~2-3 hours total)

This uses only standard, well-tested Desktop workflows — Get Data, New Measure, Manage Relationships — none of which depend on anything I authored blind.

### 1. Connect and import (10 min)

Get Data > **PostgreSQL database** > Server: `localhost:5433`, Database: `retailiq` (adjust if you didn't use the defaults from `docker-compose.yml`). Navigator: select these tables/views from the `retailiq` schema and choose **Transform Data**:

`dim_date`, `dim_customer`, `dim_product`, `dim_store`, `dim_supplier`, `dim_employee`, `fact_sales`, `fact_returns`, `fact_inventory`, `mv_customer_rfm`

**Do not import `vw_sales_detail`, `vw_returns_detail`, or `vw_inventory_detail`** — see `README.md`'s "Why the star schema, not Sprint 4's views" section for why those are the wrong shape for this model.

### 2. Shape each query (15 min)

In the Power Query Editor, for each table, open **Advanced Editor** and replace the auto-generated `M` with the corresponding block from [`power_query/source_queries.pq`](power_query/source_queries.pq) (it's the same source, just with the SCD2/audit-column cleanup steps already written). **Home > Close & Apply**.

### 3. Build relationships (15 min)

Model view > Manage Relationships > New, for each row in the table below (all default to Many-to-one, single direction, dim → fact — accept the defaults Desktop suggests):

See [`semantic_model/RetailIQ.SemanticModel/definition/relationships.tmdl`](semantic_model/RetailIQ.SemanticModel/definition/relationships.tmdl) for the full list (14 relationships) — it reads directly as a "from table.column → to table.column" spec even without opening it as a project file.

### 4. Mark the date table (2 min)

Model view > right-click `dim_date` > **Mark as date table** > Date column = `Date`. Required for every time-intelligence measure (`Revenue YTD`, `Revenue PY`, etc.) to work at all.

### 5. Add every measure (30-45 min)

Model view > select a table > **New Measure**, paste each formula from [`dax/measures_library.dax`](dax/measures_library.dax). Put `fact_sales` measures on `fact_sales`, `fact_returns` measures on `fact_returns`, `fact_inventory` measures on `fact_inventory`; for everything else, first create a disconnected `_Measures` table (New Table (DAX): `_Measures = DATATABLE("x", STRING, {{""}})`, then hide the column) and add those measures there — this is what keeps the field list organized instead of scattering unrelated measures across tables based on nothing but where they happened to compute.

Also add the `RFM Segment` calculated column on `mv_customer_rfm` (it's a column, not a measure — see the comment in `dax/measures_library.dax` for why).

### 6. Build the 6 dashboards (30-45 min each)

Follow `dashboards/01_executive_dashboard.md` through `06_finance_dashboard.md` in order — each is a complete visual-by-visual spec (chart type, fields, layout, filters, drill-through, bookmarks, tooltips).

### 7. Save as a Power BI Project

File > Save As > **Power BI Project (.pbip)** (requires the preview feature from step 1 in Path A). This regenerates `semantic_model/` and a `.Report/` folder from what you actually built — at that point, what's in this repo becomes the ground truth, generated by Desktop itself instead of hand-authored, and safe to keep committing to git going forward.
