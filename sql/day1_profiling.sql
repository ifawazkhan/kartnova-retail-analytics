/* ============================================================================
   KartNova Retail Analytics  |  day1_profiling.sql   (Day 1 - read-only)
   ----------------------------------------------------------------------------
   Profiles the stg_* tables loaded by 01_load_raw_data.sql and produces the
   example values + row counts recorded in docs/03_Data_Cleaning_Log.md.
   Nothing is changed. Section numbers = DQ-IDs in the cleaning log.
   Run:  mysql --login-path=kartnova kartnova < sql/day1_profiling.sql
   ========================================================================== */
USE kartnova;

-- Helper: real order rows only (drops footers, blanks, repeated headers, TEST rows)
CREATE OR REPLACE VIEW prof_orders AS
SELECT * FROM stg_orders WHERE order_id REGEXP '^ *[Kk][Nn]';

-- DQ-01..05  Junk rows in order files (footers, repeated headers, blanks, QA tests)
SELECT CASE WHEN order_id LIKE '---%' OR order_id LIKE '***%' THEN 'footer'
            WHEN order_id IN ('order_id','Order No')          THEN 'repeated header'
            WHEN order_id = '' OR order_id IS NULL            THEN 'blank row'
            WHEN order_id LIKE 'TEST%'                        THEN 'QA test order'
            ELSE 'other' END AS junk_type,
       region, COUNT(*) AS n
FROM stg_orders
WHERE order_id NOT REGEXP '^ *[Kk][Nn]' OR order_id IS NULL
GROUP BY junk_type, region ORDER BY junk_type, region;

-- DQ-06  Exact duplicate rows inside the same file (extra copies)
SELECT SUM(c - 1) AS exact_duplicate_rows FROM (
  SELECT COUNT(*) c FROM prof_orders
  GROUP BY order_id, line_no, order_date, customer_id, store_code, channel, sku, product_name,
           quantity, unit_price, discount, shipping_fee, payment_mode, order_status,
           delivery_date, ship_pincode, source_file
  HAVING c > 1) t;

-- DQ-07  Same order line in more than one monthly file (status updates) + target grain
SELECT (SELECT COUNT(*) FROM (SELECT UPPER(TRIM(order_id)) o, line_no FROM prof_orders
                              GROUP BY o, line_no HAVING COUNT(DISTINCT file_month) > 1) t) AS lines_in_2plus_files,
       (SELECT COUNT(*) FROM (SELECT DISTINCT UPPER(TRIM(order_id)), line_no FROM prof_orders) t) AS distinct_lines,   -- 24,175
       (SELECT COUNT(DISTINCT UPPER(TRIM(order_id))) FROM prof_orders)                           AS distinct_orders;  -- 15,036

-- DQ-08  order_id with spaces / lower case
SELECT COUNT(*) AS bad_order_id FROM prof_orders WHERE order_id COLLATE utf8mb4_bin <> UPPER(TRIM(order_id));

-- DQ-11..15  Date formats by region
SELECT region,
       CASE WHEN order_date REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN 'yyyy-mm-dd'
            WHEN order_date REGEXP '^[0-9]{2}/[0-9]{2}/[0-9]{4}$' THEN 'dd/mm/yyyy'
            WHEN order_date REGEXP '^[0-9]{2}-[0-9]{2}-[0-9]{4}$' THEN 'dd-mm-yyyy'
            WHEN order_date REGEXP '^[0-9]{5}$'                  THEN 'excel serial'
            WHEN order_date REGEXP '^[0-9]{2}[-/][0-9]{2}[-/][0-9]{2}$' THEN '2-digit year'
            WHEN order_date REGEXP '[A-Za-z]'                    THEN 'dd-Mon-yy'
            ELSE 'other' END AS fmt,
       COUNT(*) AS n
FROM prof_orders GROUP BY region, fmt ORDER BY region, fmt;

-- DQ-15  Pune (W-PUN-02) US-format dates: middle part > 12 proves month/day/year
SELECT file_month, COUNT(*) AS slash_dates,
       SUM(CAST(SUBSTRING_INDEX(SUBSTRING_INDEX(order_date,'/',2),'/',-1) AS UNSIGNED) > 12) AS provably_us
FROM prof_orders WHERE UPPER(TRIM(store_code)) = 'W-PUN-02' AND order_date LIKE '%/%'
GROUP BY file_month ORDER BY file_month;

-- DQ-16  unit_price not a plain number (Rs., ₹, thousand separators)
SELECT region, SUM(unit_price LIKE '%,%') AS with_comma, SUM(unit_price REGEXP '₹|Rs') AS with_symbol,
       SUM(unit_price NOT REGEXP '^[0-9]+(\\.[0-9]+)?$') AS not_numeric
FROM prof_orders GROUP BY region;

-- DQ-17  Discount in three scales
SELECT region, SUM(discount LIKE '%\%%') AS pct_sign, SUM(discount REGEXP '^0?\\.[0-9]+$') AS fraction,
       SUM(discount REGEXP '^[0-9]+(\\.0+)?$' AND discount + 0 >= 1) AS whole_number,
       SUM(discount = '' OR discount IS NULL) AS blank,
       SUM(REPLACE(discount,'%','') + 0 > 100 OR discount LIKE '-%') AS out_of_range
FROM prof_orders GROUP BY region;

-- DQ-18  Quantity problems
SELECT quantity, COUNT(*) AS n FROM prof_orders
WHERE quantity NOT REGEXP '^[1-9][0-9]?$' GROUP BY quantity ORDER BY n DESC;

-- DQ-19..21  Code spellings (case-sensitive)
SELECT 'channel' AS col, channel COLLATE utf8mb4_bin AS value, COUNT(*) n FROM prof_orders GROUP BY value
UNION ALL SELECT 'payment_mode', payment_mode COLLATE utf8mb4_bin, COUNT(*) FROM prof_orders GROUP BY 2
UNION ALL SELECT 'order_status', order_status COLLATE utf8mb4_bin, COUNT(*) FROM prof_orders GROUP BY 2
ORDER BY col, n DESC;

-- DQ-22..24  Key formats: store_code, sku, customer_id
SELECT SUM(store_code COLLATE utf8mb4_bin NOT REGEXP '^[NSEW]-[A-Z]{3}-[0-9]{2}$') AS bad_store_code,
       SUM(sku COLLATE utf8mb4_bin REGEXP '^KN[A-Z]{2}[0-9]{4}$')                AS sku_no_hyphen,
       SUM(sku COLLATE utf8mb4_bin NOT REGEXP '^KN-[A-Z]{2}-[0-9]{4}$')           AS sku_nonstandard,
       SUM(customer_id LIKE 'CUST-%')                                             AS cust_prefix,
       SUM(customer_id COLLATE utf8mb4_bin REGEXP '^C[0-9]{1,4}$')                AS cust_short,
       SUM(customer_id <> '' AND customer_id COLLATE utf8mb4_bin NOT REGEXP '^(C[0-9]{1,5}|CUST-[0-9]+)$') AS cust_case_space,
       SUM(customer_id = '' OR customer_id IS NULL)                               AS guest_blank
FROM prof_orders;

-- DQ-25..26  Pincode and shipping fee
SELECT ship_pincode, COUNT(*) n FROM prof_orders
WHERE ship_pincode <> '' AND ship_pincode NOT REGEXP '^[1-9][0-9]{5}$' GROUP BY ship_pincode ORDER BY n DESC LIMIT 10;
SELECT shipping_fee, COUNT(*) n FROM prof_orders
WHERE shipping_fee NOT REGEXP '^[0-9]+(\\.[0-9]+)?$' GROUP BY shipping_fee;

-- DQ-27  Store master
SELECT store_code, CONCAT('[', store_code, ']') AS shows_spaces, city, region, opened_on FROM stg_stores;

-- DQ-28..35  Customers
SELECT COUNT(*) AS master_rows, COUNT(DISTINCT customer_id) AS master_ids FROM stg_customers_master;
SELECT COUNT(*) AS delta_rows, SUM(cust_id IN (SELECT customer_id FROM stg_customers_master)) AS updates_existing
FROM stg_customers_delta;
SELECT (SELECT COUNT(*) FROM (SELECT LOWER(TRIM(email)) e FROM stg_customers_master
         WHERE email NOT IN ('', 'na') GROUP BY e HAVING COUNT(DISTINCT customer_id) > 1) t) AS emails_on_2plus_ids,
       (SELECT COUNT(*) FROM (SELECT RIGHT(REGEXP_REPLACE(mobile,'[^0-9]',''),10) m FROM stg_customers_master
         WHERE mobile <> '' GROUP BY m HAVING COUNT(DISTINCT customer_id) > 1) t) AS mobiles_on_2plus_ids;
SELECT 'gender' col, gender COLLATE utf8mb4_bin v, COUNT(*) n FROM stg_customers_master GROUP BY v
UNION ALL SELECT 'loyalty_tier', loyalty_tier COLLATE utf8mb4_bin, COUNT(*) FROM stg_customers_master GROUP BY 2
UNION ALL SELECT 'opt_in', marketing_opt_in COLLATE utf8mb4_bin, COUNT(*) FROM stg_customers_master GROUP BY 2
ORDER BY col, n DESC;
SELECT CASE WHEN mobile = '' THEN 'blank' WHEN mobile REGEXP '^[6-9][0-9]{9}$' THEN 'ok' WHEN mobile LIKE '+91%' THEN '+91'
            WHEN mobile REGEXP '^0[0-9]{10}$' THEN 'leading 0' ELSE 'other' END AS mobile_fmt, COUNT(*) n
FROM stg_customers_master GROUP BY mobile_fmt;

-- DQ-36..39  Products
SELECT COUNT(*) AS rows_, COUNT(DISTINCT UPPER(TRIM(sku))) AS skus FROM stg_products;
SELECT category COLLATE utf8mb4_bin AS category, COUNT(*) n FROM stg_products GROUP BY 1 ORDER BY 1;
SELECT sku, mrp, cost_price FROM stg_products
WHERE cost_price = '' OR REGEXP_REPLACE(cost_price,'[^0-9.]','') + 0 > REGEXP_REPLACE(mrp,'[^0-9.]','') + 0;

-- DQ-40..45  Returns
SELECT COUNT(*) AS rows_, SUM(return_id = '') AS blank_rows, SUM(order_ref LIKE 'ORD#%') AS ord_prefix,
       SUM(return_id <> '' AND UPPER(TRIM(REPLACE(order_ref,'ORD#',''))) NOT IN
           (SELECT UPPER(TRIM(order_id)) FROM prof_orders)) AS orphans
FROM stg_returns;
SELECT return_reason COLLATE utf8mb4_bin AS reason, COUNT(*) n FROM stg_returns GROUP BY 1 ORDER BY n DESC;

DROP VIEW prof_orders;
