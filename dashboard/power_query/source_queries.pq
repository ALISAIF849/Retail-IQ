// ============================================================================
// RetailIQ — Power Query M source queries (Sprint 5)
// ============================================================================
// Paste into Power BI Desktop: Get Data > PostgreSQL database > (server,
// database) > Transform Data to open the Power Query Editor, then for each
// table below: New Source > Blank Query > Advanced Editor > paste.
//
// Two parameters first (Home > Manage Parameters), so the server/database
// aren't hardcoded into every single query — standard practice for a model
// that needs to point at dev vs. staging vs. prod later without editing
// every query by hand.
//
//   PGServer   (Text, current value: "localhost:5433")
//   PGDatabase (Text, current value: "retailiq")
//
// Every query reads from analytics/sql's schema (retailiq) and — per
// dashboard/README.md's modeling decision — imports fact/dim tables
// SEPARATELY (not Sprint 4's pre-joined vw_sales_detail), so Power BI's own
// star-schema relationships do the joining, not a flattened source view.

// ============================================================================
// dim_date — imported whole, then marked as a Date Table in Power BI
// (Model view > select table > Mark as Date Table > date column = [Date]).
// Column renamed full_date -> Date to match Desktop's convention and what
// every time-intelligence DAX function (TOTALYTD, SAMEPERIODLASTYEAR, ...)
// expects to find.
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    dim_date = retailiq{[Name="dim_date"]}[Data],
    #"Renamed Columns" = Table.RenameColumns(dim_date, {{"full_date", "Date"}}),
    #"Changed Type" = Table.TransformColumnTypes(#"Renamed Columns", {{"Date", type date}})
in
    #"Changed Type"

// ============================================================================
// dim_customer — filtered to is_current = TRUE. dim_customer is SCD Type 2
// (Sprint 2); the warehouse deliberately keeps historical versions, but a
// Power BI slicer/filter should only ever show each customer once, with
// their CURRENT attributes — importing every historical version would let
// one real customer appear multiple times in a customer count/slicer.
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    dim_customer = retailiq{[Name="dim_customer"]}[Data],
    #"Filtered Current" = Table.SelectRows(dim_customer, each [is_current] = true),
    #"Removed SCD2 Columns" = Table.RemoveColumns(#"Filtered Current",
        {"effective_date", "expiry_date", "is_current", "created_at", "updated_at"})
    // SCD2 columns removed, not just hidden — they exist purely to manage
    // history in the warehouse and have no meaning once every remaining row
    // is guaranteed current. created_at/updated_at (audit timestamps) are
    // dropped too — not useful for report browsing/slicing.
in
    #"Removed SCD2 Columns"

// ============================================================================
// dim_product
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    dim_product = retailiq{[Name="dim_product"]}[Data],
    #"Removed Audit Columns" = Table.RemoveColumns(dim_product, {"created_at", "updated_at"})
in
    #"Removed Audit Columns"

// ============================================================================
// dim_store
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    dim_store = retailiq{[Name="dim_store"]}[Data],
    #"Removed Audit Columns" = Table.RemoveColumns(dim_store, {"created_at"})
in
    #"Removed Audit Columns"

// ============================================================================
// dim_supplier
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    dim_supplier = retailiq{[Name="dim_supplier"]}[Data],
    #"Removed Audit Columns" = Table.RemoveColumns(dim_supplier, {"created_at"})
in
    #"Removed Audit Columns"

// ============================================================================
// dim_employee
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    dim_employee = retailiq{[Name="dim_employee"]}[Data],
    #"Removed Audit Columns" = Table.RemoveColumns(dim_employee, {"created_at"})
in
    #"Removed Audit Columns"

// ============================================================================
// fact_sales — the largest table in the model; loaded as-is, no row-level
// transforms (all derivation happens in DAX measures, not in Power Query,
// so the logic is visible in the model rather than buried in an M step).
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    fact_sales = retailiq{[Name="fact_sales"]}[Data],
    #"Removed Audit Columns" = Table.RemoveColumns(fact_sales, {"created_at"})
in
    #"Removed Audit Columns"

// ============================================================================
// fact_returns
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    fact_returns = retailiq{[Name="fact_returns"]}[Data],
    #"Removed Audit Columns" = Table.RemoveColumns(fact_returns, {"created_at"})
in
    #"Removed Audit Columns"

// ============================================================================
// fact_inventory
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    fact_inventory = retailiq{[Name="fact_inventory"]}[Data],
    #"Removed Audit Columns" = Table.RemoveColumns(fact_inventory, {"created_at"})
in
    #"Removed Audit Columns"

// ============================================================================
// mv_customer_rfm — the one precomputed/materialized table imported as-is
// (see dashboard/README.md for why this is a deliberate exception to
// "everything else is computed live in DAX"). Related 1:1 to dim_customer.
// ============================================================================
let
    Source = PostgreSQL.Database(PGServer, PGDatabase),
    retailiq = Source{[Schema="retailiq"]}[Data],
    mv_customer_rfm = retailiq{[Name="mv_customer_rfm"]}[Data]
in
    mv_customer_rfm
