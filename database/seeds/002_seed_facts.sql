-- RetailIQ Data Warehouse — fact table seed data
--
-- Fact tables are generated set-based (not hand-written row by row) — this
-- is realistic seed-data practice at any scale, and demonstrates PostgreSQL
-- LATERAL joins, which we'll lean on again in Sprint 4's analytics queries.
-- setseed() makes the "random" data reproducible across runs.
--
-- IMPORTANT Postgres gotchas this file works around (both caught by
-- validating row-level output against a live database, not by reading the
-- SQL — the queries look correct either way):
--
-- 1. A `LATERAL` subquery that does not reference any column from the
--    preceding FROM items has no real correlation, so the planner is free
--    to evaluate it once and reuse that single result for every outer row
--    — silently producing rows that are all identical.
-- 2. Even WITH a genuine correlation reference, if the referenced value
--    repeats across outer rows (e.g. store_key, shared by ~100 rows each),
--    PostgreSQL 14+'s Memoize optimizer can cache the random pick per
--    distinct value of that reference and reuse it for every row sharing
--    it — so five stores end up "randomly" picking only five employees,
--    never their associates.
--
-- The fix for both: every LATERAL subquery below that has no other natural
-- correlation is anchored to a column that is genuinely unique per outer
-- row (`gs` in fact_sales, or the full (date_key, store_key, product_key)
-- combination in fact_inventory) — a value Memoize can never see twice, so
-- caching it is harmless.

SET search_path TO retailiq;

SELECT setseed(0.42);

-- ============================================================================
-- fact_sales: 500 illustrative line-item transactions across calendar 2025.
-- ============================================================================
INSERT INTO fact_sales (
    sale_id, sale_line_number, date_key, customer_key, product_key, store_key,
    employee_key, quantity_sold, unit_price, discount_amount, tax_amount, total_amount, payment_method
)
SELECT
    'SALE-' || LPAD(gs::TEXT, 6, '0'),
    1,
    d.date_key,
    c.customer_key,
    pr.product_key,
    st.store_key,
    e.employee_key,
    pr.qty,
    pr.unit_price,
    disc.discount_amount,
    tax.tax_amount,
    (pr.unit_price * pr.qty - disc.discount_amount + tax.tax_amount) AS total_amount,
    (ARRAY['CASH', 'CARD', 'UPI', 'WALLET', 'NET_BANKING'])[1 + floor(random() * 5)::INT]
FROM generate_series(1, 500) AS gs
CROSS JOIN LATERAL (
    SELECT date_key FROM dim_date
    WHERE full_date BETWEEN DATE '2025-01-01' AND DATE '2025-12-31'
      AND gs IS NOT NULL   -- forces per-row re-evaluation; see note above
    ORDER BY random() LIMIT 1
) d
CROSS JOIN LATERAL (
    SELECT customer_key FROM dim_customer WHERE is_current AND gs IS NOT NULL ORDER BY random() LIMIT 1
) c
CROSS JOIN LATERAL (
    SELECT store_key FROM dim_store WHERE is_active AND gs IS NOT NULL ORDER BY random() LIMIT 1
) st
-- Employee is correlated to the store picked above: whoever rings up a sale
-- works at that store. This is why `e` must come after `st` in the FROM list.
CROSS JOIN LATERAL (
    -- store_key alone repeats ~100x across the 500 rows, which is exactly
    -- the kind of correlation value Memoize would cache on (see file header
    -- note) — gs is added purely to keep the cache key unique per row.
    SELECT employee_key FROM dim_employee
    WHERE store_key = st.store_key AND is_active AND gs IS NOT NULL
    ORDER BY random() LIMIT 1
) e
CROSS JOIN LATERAL (
    SELECT product_key, unit_price, (1 + floor(random() * 4))::INT AS qty
    FROM dim_product WHERE is_active AND gs IS NOT NULL ORDER BY random() LIMIT 1
) pr
-- 25% of line items carry a flat 10% discount — illustrative promo pattern.
CROSS JOIN LATERAL (
    SELECT ROUND((pr.unit_price * pr.qty * (CASE WHEN random() < 0.25 THEN 0.10 ELSE 0 END))::NUMERIC, 2)
        AS discount_amount
) disc
-- 18% GST on the post-discount amount (standard Indian retail GST slab).
CROSS JOIN LATERAL (
    SELECT ROUND(((pr.unit_price * pr.qty - disc.discount_amount) * 0.18)::NUMERIC, 2) AS tax_amount
) tax;

-- ============================================================================
-- fact_inventory: daily snapshots for one representative week
-- (2025-06-01..2025-06-07) across every active store x active product —
-- 5 stores x 20 products x 7 days = 700 rows.
-- ============================================================================
INSERT INTO fact_inventory (
    date_key, product_key, store_key, supplier_key, quantity_on_hand,
    quantity_on_order, reorder_level, unit_cost, stock_value
)
SELECT
    d.date_key,
    p.product_key,
    s.store_key,
    sup.supplier_key,
    qty.quantity_on_hand,
    qty.quantity_on_order,
    20 AS reorder_level,
    p.unit_cost,
    ROUND((qty.quantity_on_hand * p.unit_cost)::NUMERIC, 2) AS stock_value
FROM dim_date d
CROSS JOIN dim_store s
CROSS JOIN dim_product p
-- Anchored to the FULL (date_key, store_key, product_key) combination, not
-- just product_key alone — that combination is unique per outer row in this
-- real cross join (no repeats), so Memoize can never cache-collide on it.
-- Anchoring on product_key alone (repeats 35x: 5 stores x 7 days) was the
-- original bug — see file header note.
CROSS JOIN LATERAL (
    SELECT supplier_key FROM dim_supplier
    WHERE p.product_key IS NOT NULL AND d.date_key IS NOT NULL AND s.store_key IS NOT NULL
    ORDER BY random() LIMIT 1
) sup
CROSS JOIN LATERAL (
    SELECT (10 + floor(random() * 90))::INT AS quantity_on_hand,
           floor(random() * 30)::INT AS quantity_on_order
    WHERE p.product_key IS NOT NULL AND d.date_key IS NOT NULL AND s.store_key IS NOT NULL
) qty
WHERE d.full_date BETWEEN DATE '2025-06-01' AND DATE '2025-06-07'
  AND s.is_active
  AND p.is_active
ON CONFLICT (date_key, product_key, store_key) DO NOTHING;

-- ============================================================================
-- fact_returns: 30 returns sampled from existing fact_sales rows, 1-14 days
-- after the original sale. quantity_returned never exceeds quantity_sold.
-- ============================================================================
INSERT INTO fact_returns (
    return_id, date_key, original_sales_key, customer_key, product_key, store_key,
    employee_key, quantity_returned, refund_amount, return_reason
)
SELECT
    'RET-' || LPAD(fs.rn::TEXT, 5, '0'),
    rd.date_key,
    fs.sales_key,
    fs.customer_key,
    fs.product_key,
    fs.store_key,
    fs.employee_key,
    qty.quantity_returned,
    ROUND((fs.unit_price * qty.quantity_returned)::NUMERIC, 2),
    (ARRAY['DEFECTIVE', 'WRONG_ITEM', 'SIZE_ISSUE', 'CHANGED_MIND', 'DAMAGED_IN_TRANSIT', 'OTHER'])
        [1 + floor(random() * 6)::INT]
FROM (
    SELECT sales_key, customer_key, product_key, store_key, employee_key,
           quantity_sold, unit_price, date_key, row_number() OVER () AS rn
    FROM fact_sales
    ORDER BY random()
    LIMIT 30
) fs
JOIN dim_date sd ON sd.date_key = fs.date_key
-- Genuinely correlated to fs.quantity_sold — no hoisting risk here.
CROSS JOIN LATERAL (
    SELECT LEAST(fs.quantity_sold, (1 + floor(random() * fs.quantity_sold))::INT) AS quantity_returned
) qty
-- Two steps, deliberately: computing the target date and looking it up in
-- the same subquery (`WHERE full_date = sd.full_date + floor(random()*14)`)
-- is a real bug — a volatile expression inside a WHERE clause is
-- re-evaluated for every row PostgreSQL scans while searching dim_date, so
-- each of ~1,000 candidate rows gets compared against its own independently
-- randomized offset, and LIMIT 1 usually finds zero matches. Computing the
-- target date once first, then doing a plain equality lookup against that
-- fixed value, avoids it.
CROSS JOIN LATERAL (
    SELECT sd.full_date + ((1 + floor(random() * 14))::INT) AS target_date
) tgt
CROSS JOIN LATERAL (
    SELECT date_key FROM dim_date WHERE full_date = tgt.target_date LIMIT 1
) rd;
