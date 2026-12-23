-- RetailIQ Data Warehouse — dimension seed data
--
-- dim_date is generated programmatically via generate_series rather than
-- hand-written INSERTs — this is the standard technique for date dimensions
-- (writing 1,000+ literal rows by hand is not how this is done anywhere).
-- All other dimensions use realistic, hand-authored sample data.

SET search_path TO retailiq;

-- ============================================================================
-- dim_date: 2024-01-01 through 2026-12-31 (3 years, covers seed fact data
-- plus headroom for forward-looking forecasting work in Sprint 6).
-- ============================================================================
INSERT INTO dim_date (
    date_key, full_date, day_of_month, day_name, day_of_week_iso, day_of_year,
    week_of_year, month_num, month_name, quarter, year, is_weekend, is_holiday,
    fiscal_year, fiscal_quarter
)
SELECT
    (EXTRACT(YEAR FROM d) * 10000 + EXTRACT(MONTH FROM d) * 100 + EXTRACT(DAY FROM d))::INTEGER AS date_key,
    d::DATE AS full_date,
    EXTRACT(DAY FROM d)::SMALLINT AS day_of_month,
    TO_CHAR(d, 'Day') AS day_name,
    EXTRACT(ISODOW FROM d)::SMALLINT AS day_of_week_iso,
    EXTRACT(DOY FROM d)::SMALLINT AS day_of_year,
    EXTRACT(WEEK FROM d)::SMALLINT AS week_of_year,
    EXTRACT(MONTH FROM d)::SMALLINT AS month_num,
    TO_CHAR(d, 'Month') AS month_name,
    EXTRACT(QUARTER FROM d)::SMALLINT AS quarter,
    EXTRACT(YEAR FROM d)::SMALLINT AS year,
    (EXTRACT(ISODOW FROM d) IN (6, 7)) AS is_weekend,
    FALSE AS is_holiday,
    -- Indian fiscal year runs Apr(Y)-Mar(Y+1), named by its starting year.
    (CASE WHEN EXTRACT(MONTH FROM d) >= 4 THEN EXTRACT(YEAR FROM d) ELSE EXTRACT(YEAR FROM d) - 1 END)::SMALLINT
        AS fiscal_year,
    -- Fiscal quarter: Q1=Apr-Jun, Q2=Jul-Sep, Q3=Oct-Dec, Q4=Jan-Mar.
    (((EXTRACT(MONTH FROM d)::INTEGER + 8) % 12) / 3 + 1)::SMALLINT AS fiscal_quarter
FROM generate_series('2024-01-01'::DATE, '2026-12-31'::DATE, INTERVAL '1 day') AS d
ON CONFLICT (date_key) DO NOTHING;

-- Mark a handful of well-known Indian national holidays across the range as
-- illustrative data (not exhaustive) — demonstrates the is_holiday flag is
-- actually usable, e.g. for "sales lift on holidays" analysis in Sprint 4.
UPDATE dim_date SET is_holiday = TRUE
WHERE full_date IN (
    '2024-01-26', '2024-08-15', '2024-10-02', '2024-11-01', '2024-12-25',
    '2025-01-26', '2025-08-15', '2025-10-02', '2025-11-01', '2025-12-25',
    '2026-01-26', '2026-08-15', '2026-10-02', '2026-11-01', '2026-12-25'
);

-- ============================================================================
-- dim_store: 5 stores across 4 regions
-- ============================================================================
INSERT INTO dim_store (store_id, store_name, store_type, address_line1, city, state, postal_code, region, open_date) VALUES
    ('STR-001', 'RetailIQ Flagship Mumbai',   'FLAGSHIP', '12 Linking Road',        'Mumbai',    'Maharashtra', '400050', 'West',  '2019-03-15'),
    ('STR-002', 'RetailIQ Standard Delhi',    'STANDARD', '45 Connaught Place',     'Delhi',     'Delhi',       '110001', 'North', '2020-06-01'),
    ('STR-003', 'RetailIQ Standard Bengaluru','STANDARD', '78 MG Road',             'Bengaluru', 'Karnataka',   '560001', 'South', '2020-09-20'),
    ('STR-004', 'RetailIQ Outlet Pune',       'OUTLET',   '23 FC Road',             'Pune',      'Maharashtra', '411005', 'West',  '2021-11-10'),
    ('STR-005', 'RetailIQ Online',            'ONLINE',   NULL,                     'Bengaluru', 'Karnataka',   '560002', 'South', '2022-01-01')
ON CONFLICT (store_id) DO NOTHING;

-- ============================================================================
-- dim_supplier: 8 suppliers
-- ============================================================================
INSERT INTO dim_supplier (supplier_id, supplier_name, contact_name, email, phone, city, state, lead_time_days) VALUES
    ('SUP-001', 'Everest Textiles Pvt Ltd',    'Ramesh Iyer',    'ramesh@everesttex.example',   '+91-9820011122', 'Mumbai',    'Maharashtra', 7),
    ('SUP-002', 'Northline Electronics',       'Priya Nair',     'priya@northline.example',     '+91-9830022233', 'Delhi',     'Delhi',       14),
    ('SUP-003', 'Deccan Footwear Co',          'Arjun Rao',      'arjun@deccanfw.example',       '+91-9840033344', 'Bengaluru', 'Karnataka',   10),
    ('SUP-004', 'Coastal Home Goods',          'Meera Pillai',   'meera@coastalhome.example',    '+91-9850044455', 'Kochi',     'Kerala',      12),
    ('SUP-005', 'Himalayan Sportswear',        'Karan Thapa',    'karan@himalayansport.example', '+91-9860055566', 'Chandigarh','Punjab',       9),
    ('SUP-006', 'Sunrise Beauty Supplies',     'Anita Desai',    'anita@sunrisebeauty.example',  '+91-9870066677', 'Ahmedabad', 'Gujarat',      6),
    ('SUP-007', 'Metro Kitchenware Ltd',       'Vikram Seth',    'vikram@metrokitchen.example',  '+91-9880077788', 'Pune',      'Maharashtra', 11),
    ('SUP-008', 'Bharat Toys & Games',         'Sanjana Rao',    'sanjana@bharattoys.example',   '+91-9890088899', 'Chennai',   'Tamil Nadu',    8)
ON CONFLICT (supplier_id) DO NOTHING;

-- ============================================================================
-- dim_product: 20 products across 6 categories
-- ============================================================================
INSERT INTO dim_product (product_id, sku, product_name, category, subcategory, brand, unit_price, unit_cost, size, color) VALUES
    ('PRD-101', 'APP-TS-BLK-M',  'Classic Cotton T-Shirt',       'Apparel',     'T-Shirts',    'UrbanThread', 599.00,  240.00, 'M',  'Black'),
    ('PRD-102', 'APP-TS-WHT-L',  'Classic Cotton T-Shirt',       'Apparel',     'T-Shirts',    'UrbanThread', 599.00,  240.00, 'L',  'White'),
    ('PRD-103', 'APP-JN-BLU-32', 'Slim Fit Denim Jeans',         'Apparel',     'Jeans',       'UrbanThread', 1899.00, 820.00, '32', 'Blue'),
    ('PRD-104', 'APP-JK-BLK-M',  'Windproof Zip Jacket',         'Apparel',     'Jackets',     'Himalayan',   2499.00, 1100.00,'M',  'Black'),
    ('PRD-105', 'ELE-EB-BLK',    'Wireless Earbuds Pro',         'Electronics', 'Audio',       'Northline',   3499.00, 1900.00, NULL, 'Black'),
    ('PRD-106', 'ELE-PB-10K',    'Power Bank 10000mAh',          'Electronics', 'Accessories', 'Northline',   1299.00, 650.00,  NULL, 'Grey'),
    ('PRD-107', 'ELE-SW-BLK',    'Smartwatch Series 3',          'Electronics', 'Wearables',   'Northline',   5999.00, 3200.00, NULL, 'Black'),
    ('PRD-108', 'FTW-SN-WHT-9',  'Everyday Sneakers',            'Footwear',    'Sneakers',    'Deccan',      2199.00, 980.00,  '9',  'White'),
    ('PRD-109', 'FTW-SN-BLK-8',  'Everyday Sneakers',            'Footwear',    'Sneakers',    'Deccan',      2199.00, 980.00,  '8',  'Black'),
    ('PRD-110', 'FTW-SD-TAN-9',  'Leather Sandals',              'Footwear',    'Sandals',     'Deccan',      1499.00, 620.00,  '9',  'Tan'),
    ('PRD-111', 'HOM-CW-SS-24',  'Stainless Steel Cookware Set', 'Home',        'Kitchenware', 'Metro',       3299.00, 1750.00, '24pc', NULL),
    ('PRD-112', 'HOM-BD-DBL',    'Cotton Bedsheet Set (Double)', 'Home',        'Bedding',     'Coastal',     1799.00, 780.00, 'Double', 'Blue'),
    ('PRD-113', 'HOM-CT-4PC',    'Ceramic Dinner Set 4pc',       'Home',        'Dinnerware',  'Coastal',     1999.00, 900.00, '4pc',  'White'),
    ('PRD-114', 'BTY-FW-100',    'Herbal Face Wash 100ml',       'Beauty',      'Skincare',    'Sunrise',     249.00,  95.00,  '100ml', NULL),
    ('PRD-115', 'BTY-SH-200',    'Argan Oil Shampoo 200ml',      'Beauty',      'Haircare',    'Sunrise',     349.00,  140.00, '200ml', NULL),
    ('PRD-116', 'BTY-LP-SET',    'Matte Lipstick Set (3pc)',     'Beauty',      'Makeup',      'Sunrise',     799.00,  310.00, '3pc',  NULL),
    ('PRD-117', 'TOY-BLK-100',   'Building Blocks Set 100pc',    'Toys',        'Construction','Bharat',      899.00,  380.00, '100pc', NULL),
    ('PRD-118', 'TOY-RC-CAR',    'Remote Control Car',           'Toys',        'Vehicles',    'Bharat',      1499.00, 640.00, NULL,   'Red'),
    ('PRD-119', 'TOY-PZL-500',   'Jigsaw Puzzle 500pc',          'Toys',        'Puzzles',     'Bharat',      499.00,  190.00, '500pc', NULL),
    ('PRD-120', 'APP-SC-GRN-FR', 'Winter Scarf',                 'Apparel',     'Accessories', 'Himalayan',   699.00,  260.00, 'Free', 'Green')
ON CONFLICT (product_id) DO NOTHING;

-- ============================================================================
-- dim_employee: 1 regional manager, 5 store managers (report to regional
-- manager), 4 sales associates (report to their store's manager)
-- ============================================================================
INSERT INTO dim_employee (employee_id, first_name, last_name, email, job_title, department, store_key, manager_employee_key, hire_date) VALUES
    ('EMP-001', 'Aditya', 'Sharma', 'aditya.sharma@retailiq.example', 'Regional Manager', 'Operations', NULL, NULL, '2018-04-01')
ON CONFLICT (employee_id) DO NOTHING;

INSERT INTO dim_employee (employee_id, first_name, last_name, email, job_title, department, store_key, manager_employee_key, hire_date)
SELECT 'EMP-00' || (1 + s.store_key), fn, ln, LOWER(fn) || '.' || LOWER(ln) || '@retailiq.example',
       'Store Manager', 'Operations', s.store_key,
       (SELECT employee_key FROM dim_employee WHERE employee_id = 'EMP-001'),
       hire_date
FROM dim_store s
JOIN (VALUES
    (1, 'Neha', 'Verma',  DATE '2019-05-10'),
    (2, 'Rohit', 'Malhotra', DATE '2020-07-01'),
    (3, 'Kavya', 'Reddy', DATE '2020-10-15'),
    (4, 'Suresh', 'Patil', DATE '2021-12-01'),
    (5, 'Divya', 'Krishnan', DATE '2022-02-01')
) AS mgr(store_key, fn, ln, hire_date) ON mgr.store_key = s.store_key
ON CONFLICT (employee_id) DO NOTHING;

INSERT INTO dim_employee (employee_id, first_name, last_name, email, job_title, department, store_key, manager_employee_key, hire_date)
SELECT assoc.employee_id, assoc.fn, assoc.ln,
       LOWER(assoc.fn) || '.' || LOWER(assoc.ln) || '@retailiq.example',
       'Sales Associate', 'Sales', assoc.store_key, mgr.employee_key, assoc.hire_date
FROM (VALUES
    ('EMP-011', 'Ishaan', 'Bose',     1, DATE '2022-03-01'),
    ('EMP-012', 'Ananya', 'Kulkarni', 2, DATE '2022-04-15'),
    ('EMP-013', 'Farhan', 'Sheikh',   3, DATE '2022-06-01'),
    ('EMP-014', 'Pooja',  'Joshi',    4, DATE '2022-08-20')
) AS assoc(employee_id, fn, ln, store_key, hire_date)
JOIN dim_employee mgr ON mgr.employee_id = 'EMP-00' || (1 + assoc.store_key)
ON CONFLICT (employee_id) DO NOTHING;

-- ============================================================================
-- dim_customer: 15 customers
-- ============================================================================
INSERT INTO dim_customer (customer_id, first_name, last_name, email, phone, gender, birth_date, loyalty_tier, city, state, registration_date) VALUES
    ('CUS-001', 'Aarav',   'Mehta',    'aarav.mehta@example.com',    '+91-9000000001', 'MALE',   '1990-02-14', 'GOLD',     'Mumbai',    'Maharashtra', '2021-01-15'),
    ('CUS-002', 'Diya',    'Kapoor',   'diya.kapoor@example.com',    '+91-9000000002', 'FEMALE', '1995-06-20', 'PLATINUM', 'Delhi',     'Delhi',       '2020-11-03'),
    ('CUS-003', 'Vivaan',  'Chatterjee','vivaan.c@example.com',      '+91-9000000003', 'MALE',   '1988-11-05', 'SILVER',   'Bengaluru', 'Karnataka',   '2022-02-20'),
    ('CUS-004', 'Ira',     'Menon',    'ira.menon@example.com',      '+91-9000000004', 'FEMALE', '1993-03-30', 'STANDARD', 'Pune',      'Maharashtra', '2023-05-11'),
    ('CUS-005', 'Kabir',   'Singh',    'kabir.singh@example.com',    '+91-9000000005', 'MALE',   '1985-09-17', 'GOLD',     'Delhi',     'Delhi',       '2019-07-08'),
    ('CUS-006', 'Myra',    'Iyer',     'myra.iyer@example.com',      '+91-9000000006', 'FEMALE', '1998-12-01', 'STANDARD', 'Chennai',   'Tamil Nadu',  '2023-09-25'),
    ('CUS-007', 'Reyansh', 'Gupta',    'reyansh.gupta@example.com',  '+91-9000000007', 'MALE',   '1991-04-22', 'SILVER',   'Mumbai',    'Maharashtra', '2021-12-19'),
    ('CUS-008', 'Anika',   'Bhatt',    'anika.bhatt@example.com',    '+91-9000000008', 'FEMALE', '1996-08-09', 'GOLD',     'Bengaluru', 'Karnataka',   '2020-03-14'),
    ('CUS-009', 'Vihaan',  'Joshi',    'vihaan.joshi@example.com',   '+91-9000000009', 'MALE',   '1989-01-27', 'STANDARD', 'Pune',      'Maharashtra', '2023-01-30'),
    ('CUS-010', 'Saanvi',  'Nair',     'saanvi.nair@example.com',    '+91-9000000010', 'FEMALE', '1994-07-13', 'PLATINUM', 'Kochi',     'Kerala',      '2018-10-02'),
    ('CUS-011', 'Arjun',   'Rao',      'arjun.rao.c@example.com',    '+91-9000000011', 'MALE',   '1992-05-19', 'SILVER',   'Chennai',   'Tamil Nadu',  '2022-06-07'),
    ('CUS-012', 'Zara',    'Khan',     'zara.khan@example.com',      '+91-9000000012', 'FEMALE', '1997-10-11', 'STANDARD', 'Delhi',     'Delhi',       '2023-11-16'),
    ('CUS-013', 'Advait',  'Deshmukh', 'advait.d@example.com',       '+91-9000000013', 'MALE',   '1986-02-28', 'GOLD',     'Mumbai',    'Maharashtra', '2019-04-21'),
    ('CUS-014', 'Kiara',   'Pillai',   'kiara.pillai@example.com',   '+91-9000000014', 'FEMALE', '1999-09-06', 'STANDARD', 'Bengaluru', 'Karnataka',   '2024-01-09'),
    ('CUS-015', 'Dhruv',   'Agarwal',  'dhruv.agarwal@example.com',  '+91-9000000015', 'MALE',   '1990-12-24', 'SILVER',   'Chennai',   'Tamil Nadu',  '2021-08-13')
-- Conflict target must match the partial unique index exactly (customer_id
-- WHERE is_current) since dim_customer has no unconditional unique
-- constraint on customer_id — SCD2 rows legitimately repeat it.
ON CONFLICT (customer_id) WHERE is_current DO NOTHING;
