/* ============================================================================
   KartNova Retail Analytics  |  day2_manual_checks.sql   (read-only)
   ----------------------------------------------------------------------------
   Manual spot-checks of the Day 2 build. Run ONE block at a time in Workbench
   (put the cursor inside it and press Ctrl/Cmd + Enter), compare with the
   "Expect" comment, and note the result in your PR.
   ========================================================================== */
USE kartnova;

-- CHECK 1 - Row-count trail: where did the 27,178 staged rows go?
-- Expect: 27,178 -> 27,100 (78 junk) -> 24,175 (latest version per line) -> 24,175
SELECT 'staged rows' AS step, COUNT(*) AS n_rows FROM stg_orders
UNION ALL SELECT 'real order rows (junk removed)', COUNT(*) FROM wrk_order_line
UNION ALL SELECT 'one row per order line',          COUNT(*) FROM wrk_order_line WHERE rn = 1
UNION ALL SELECT 'fact_order_line',                 COUNT(*) FROM fact_order_line;

-- CHECK 2 - The 78 junk rows are really junk
-- Expect: footers 24, repeated headers 6, blank rows 31, test orders 17 (= 78)
SELECT CASE WHEN order_id LIKE '---%' OR order_id LIKE '***%' THEN 'footer'
            WHEN order_id IN ('order_id', 'Order No')          THEN 'repeated header'
            WHEN order_id = '' OR order_id IS NULL             THEN 'blank row'
            WHEN order_id LIKE 'TEST%'                         THEN 'test order'
            ELSE 'OTHER - investigate!' END AS junk_type,
       COUNT(*) AS n_rows
FROM stg_orders
WHERE order_id NOT REGEXP '^ *[Kk][Nn]' OR order_id IS NULL
GROUP BY junk_type;

-- CHECK 3 - Trace 5 random lines back to the raw file
-- For each row: open raw_data/orders/<region>/<source_file> in VS Code, Cmd+F the order_id,
-- compare values, and recompute net with a calculator: quantity x unit_price x (1 - discount_pct/100).
-- Expect: your calculator = net_amount (to the paisa); the value matches the LATEST file containing the line.
SELECT order_id, line_no, order_date, sku, quantity, unit_price, discount_pct, net_amount,
       ROUND(quantity * unit_price * (1 - discount_pct / 100), 2) AS my_recalc,
       order_status, source_file
FROM fact_order_line
ORDER BY RAND()
LIMIT 5;

-- CHECK 4 - One order end-to-end (raw versions -> clean line -> return -> dimensions)
-- Expect: two raw versions of line 1 (Apr 'delivered', May 'Returned'); clean status Returned;
--         net 989.10; return RT000069 refund 989.10, reason 'Quality not as expected'.
SELECT stg_id, order_id, line_no, order_date, sku, unit_price, discount, order_status, file_month
FROM stg_orders WHERE UPPER(TRIM(order_id)) = 'KNS250400212' ORDER BY line_no, file_month;
SELECT order_id, line_no, order_date, sku, quantity, unit_price, discount_pct, net_amount, order_status
FROM fact_order_line WHERE order_id = 'KNS250400212';
SELECT r.return_id, s.refund_amt AS raw_refund, r.refund_amount, s.return_reason AS raw_reason, r.return_reason
FROM fact_return r JOIN stg_returns s ON s.return_id = r.return_id
WHERE r.order_id = 'KNS250400212';

-- CHECK 5 - Pune US dates (DQ-15)
-- Expect: raw '08/15/2025' -> 2025-08-15 (month first). Every clean date is in its file month or the month before.
SELECT s.order_date AS raw_date, w.order_date AS clean_date, w.file_month, w.order_id
FROM wrk_order_line w JOIN stg_orders s ON s.stg_id = w.stg_id
WHERE w.us_date AND s.order_date LIKE '%/%'
ORDER BY RAND() LIMIT 10;
-- Expect 0:
SELECT COUNT(*) AS dates_outside_file_window
FROM wrk_order_line
WHERE DATE_FORMAT(order_date, '%Y-%m') NOT IN
      (file_month, DATE_FORMAT(STR_TO_DATE(CONCAT(file_month, '-01'), '%Y-%m-%d') - INTERVAL 1 MONTH, '%Y-%m'));

-- CHECK 6 - Every other date layout parsed correctly (one raw example of each)
-- Expect: '45767' -> 2025-04-20 (Excel day 1 = 1900-01-01), '05/04/25' -> 2025-04-05, '02-Apr-25' -> 2025-04-02, '01-04-2025' -> 2025-04-01
SELECT s.order_date AS raw_date, w.order_date AS clean_date, s.region
FROM wrk_order_line w JOIN stg_orders s ON s.stg_id = w.stg_id
WHERE s.order_date IN ('45767', '05/04/25', '02-Apr-25', '01-04-2025')
GROUP BY s.order_date, w.order_date, s.region;

-- CHECK 7 - Messy numbers before -> after (DQ-16, DQ-17, DQ-18)
-- Expect: '1,299.00' / 'Rs. 1299' / '₹999' -> plain numbers; '10%' / '0.1' / '10' -> 10.00; '2 pcs' -> 2, '-1' -> 1
SELECT s.unit_price AS raw_price, f.unit_price, s.discount AS raw_discount, f.discount_pct,
       s.quantity AS raw_qty, f.quantity
FROM fact_order_line f
JOIN wrk_order_line w ON w.order_id = f.order_id AND w.line_no = f.line_no AND w.rn = 1
JOIN stg_orders s     ON s.stg_id = w.stg_id
WHERE s.unit_price REGEXP '[,₹R]' OR s.discount REGEXP '%|^0\\.' OR s.quantity REGEXP '[a-z]|-'
ORDER BY RAND() LIMIT 15;

-- CHECK 8 - Code lists before -> after (DQ-19, DQ-20, DQ-21)
-- Expect: payment 26 raw spellings -> 8 clean values; channel 12 -> 3; status 17 -> 6
SELECT 'payment_mode' AS col,
       (SELECT COUNT(DISTINCT pay_raw COLLATE utf8mb4_bin) FROM wrk_order_line) AS raw_spellings,
       (SELECT COUNT(DISTINCT payment_mode) FROM fact_order_line)                    AS clean_values
UNION ALL SELECT 'channel',
       (SELECT COUNT(DISTINCT channel_raw COLLATE utf8mb4_bin) FROM wrk_order_line),
       (SELECT COUNT(DISTINCT channel) FROM fact_order_line)
UNION ALL SELECT 'order_status',
       (SELECT COUNT(DISTINCT status_raw COLLATE utf8mb4_bin) FROM wrk_order_line),
       (SELECT COUNT(DISTINCT order_status) FROM fact_order_line);

-- CHECK 9 - Duplicate registrations really are the same person (DQ-29)
-- Expect: each pair shares an email or a mobile; the master ID has the earlier signup date.
SELECT d.customer_id, d.full_name, d.email, d.mobile, d.signup_date,
       m.customer_id AS master_id, m.full_name AS master_name, m.email AS master_email,
       m.mobile AS master_mobile, m.signup_date AS master_signup
FROM dim_customer d JOIN dim_customer m ON m.customer_id = d.master_customer_id
WHERE d.customer_id <> d.master_customer_id
ORDER BY RAND() LIMIT 10;

-- CHECK 10 - Delta beats master (DQ-30)
-- Expect: for an ID in both files, dim_customer shows the DELTA values and source = 'delta'.
SELECT 'master' AS file, customer_id, city, loyalty_tier AS tier, email FROM stg_customers_master
WHERE customer_id = (SELECT MIN(cust_id) FROM stg_customers_delta WHERE cust_id IN (SELECT customer_id FROM stg_customers_master))
UNION ALL
SELECT 'delta', cust_id, city, tier, email FROM stg_customers_delta
WHERE cust_id = (SELECT MIN(cust_id) FROM stg_customers_delta WHERE cust_id IN (SELECT customer_id FROM stg_customers_master))
UNION ALL
SELECT CONCAT('CLEAN (', source, ')'), customer_id, city, loyalty_tier, email FROM dim_customer
WHERE customer_id = (SELECT MIN(cust_id) FROM stg_customers_delta WHERE cust_id IN (SELECT customer_id FROM stg_customers_master));

-- CHECK 11 - Product price revision: latest row wins (DQ-37)
-- Expect: KN-BS-0005 raw rows MRP 549 (2024) and 499 (Dec 2025); dim_product = 499.
SELECT sku, mrp, cost_price, last_updated FROM stg_products WHERE TRIM(sku) = 'KN-BS-0005';
SELECT sku, mrp, cost_price, last_updated FROM dim_product   WHERE sku = 'KN-BS-0005';

-- CHECK 12 - Net sales by region adds up to the total (no rows lost between groupings)
-- Expect: the 4 regions sum to 468.75 lakh
SELECT region, ROUND(SUM(net_amount) / 1e5, 2) AS net_sales_lakh
FROM fact_order_line WHERE order_status NOT IN ('Cancelled', 'RTO')
GROUP BY region WITH ROLLUP;
