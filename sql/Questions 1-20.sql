USE kartnova;

/* ===== A. SALES PERFORMANCE ================================================ */

-- Q1. Headline KPIs for FY 2025-26: net sales (Rs lakh), orders, AOV, units, gross margin %.
--     WORKED EXAMPLE
-- SELECT
--   ROUND(SUM(net_amount) / 1e5, 2)                                         AS net_sales_lakh,
--   COUNT(DISTINCT order_id)                                                AS orders,
--   ROUND(SUM(net_amount) / COUNT(DISTINCT order_id), 0)                    AS aov_inr,
--   SUM(quantity)                                                           AS units,
--   ROUND(100 * (SUM(net_amount) - SUM(cost_amount)) / SUM(net_amount), 1) AS gross_margin_pct
-- FROM fact_order_line
-- WHERE order_status NOT IN ('Cancelled', 'RTO');

-- Q2. Monthly net sales trend: peak month vs the average month
-- WITH monthly AS (                                   -- step 1: one row per month
--   SELECT d.month_start,
--          ROUND(SUM(f.net_amount) / 1e5, 2) AS net_sales_lakh
--   FROM fact_order_line f
--   JOIN dim_date d ON d.date_key = f.order_date      -- the date dimension gives us month_start
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')  -- same sales filter as Q1
--   GROUP BY d.month_start
-- )
-- SELECT month_start,                                 -- step 2: compare each month to the average
--        net_sales_lakh,
--        ROUND(AVG(net_sales_lakh) OVER (), 2)                  AS avg_month_lakh,
--        ROUND(net_sales_lakh / AVG(net_sales_lakh) OVER (), 2) AS x_avg,
--        RANK() OVER (ORDER BY net_sales_lakh DESC)             AS rnk
-- FROM monthly
-- ORDER BY month_start;

-- Q3. Net sales by region, H1 (Apr-Sep) vs H2 (Oct-Mar), growth %
-- SELECT
--   region,
--   ROUND(SUM(CASE WHEN order_date <  '2025-10-01' THEN net_amount END) / 1e5, 2) AS h1_lakh,
--   ROUND(SUM(CASE WHEN order_date >= '2025-10-01' THEN net_amount END) / 1e5, 2) AS h2_lakh,
--   ROUND(100 * ( SUM(CASE WHEN order_date >= '2025-10-01' THEN net_amount END)
--               / SUM(CASE WHEN order_date <  '2025-10-01' THEN net_amount END) - 1), 1) AS growth_pct,
--   ROUND(SUM(net_amount) / 1e5, 2) AS fy_lakh
-- FROM fact_order_line
-- WHERE order_status NOT IN ('Cancelled', 'RTO')
-- GROUP BY region WITH ROLLUP;

-- Q4. Target vs actual (net sales AFTER refunds) by region and month
-- WITH sales AS (            -- 1. net sales per region per month (same filter as Q1-Q3)
--   SELECT region, DATE_FORMAT(order_date, '%Y-%m-01') AS month_start, SUM(net_amount) AS net
--   FROM fact_order_line
--   WHERE order_status NOT IN ('Cancelled', 'RTO')
--   GROUP BY region, month_start
-- ),
-- orders AS (                -- 2. one row per order: its region and order month
--   SELECT DISTINCT order_id, region, DATE_FORMAT(order_date, '%Y-%m-01') AS month_start
--   FROM fact_order_line
-- ),
-- refunds AS (               -- 3. refunds credited back to the month the ORDER was placed
--   SELECT o.region, o.month_start, SUM(r.refund_amount) AS refund
--   FROM fact_return r
--   JOIN orders o USING (order_id)
--   GROUP BY o.region, o.month_start
-- ),
-- monthly AS (               -- 4. target vs actual, all 48 region-months
--   SELECT t.region, t.month_start, t.target_inr,
--          COALESCE(s.net, 0) - COALESCE(rf.refund, 0) AS net_after_refunds
--   FROM fact_target t
--   LEFT JOIN sales   s  ON s.region  = t.region AND s.month_start  = t.month_start
--   LEFT JOIN refunds rf ON rf.region = t.region AND rf.month_start = t.month_start
-- )
-- SELECT region,                                                     -- 5. summary per region
--        ROUND(SUM(target_inr) / 1e5, 2)                         AS fy_target_lakh,
--        ROUND(SUM(net_after_refunds) / 1e5, 2)                  AS fy_actual_lakh,
--        ROUND(100 * SUM(net_after_refunds) / SUM(target_inr), 1) AS fy_achievement_pct,
--        SUM(net_after_refunds < target_inr)                     AS months_missed,
--        ROUND(MIN(100 * net_after_refunds / target_inr), 1)     AS worst_month_pct
-- FROM monthly
-- GROUP BY region WITH ROLLUP;

-- Q5. Channel mix (% of net sales) by fiscal quarter
-- SELECT
--   d.fiscal_quarter,
--   ROUND(100 * SUM(CASE WHEN f.channel = 'App'     THEN f.net_amount END) / SUM(f.net_amount), 1) AS app_pct,
--   ROUND(100 * SUM(CASE WHEN f.channel = 'Website' THEN f.net_amount END) / SUM(f.net_amount), 1) AS website_pct,
--   ROUND(100 * SUM(CASE WHEN f.channel = 'Store'   THEN f.net_amount END) / SUM(f.net_amount), 1) AS store_pct,
--   ROUND(SUM(CASE WHEN f.channel = 'App' THEN f.net_amount END) / 1e5, 2)                          AS app_lakh,
--   ROUND(SUM(f.net_amount) / 1e5, 2)                                                               AS total_lakh
-- FROM fact_order_line f
-- JOIN dim_date d ON d.date_key = f.order_date
-- WHERE f.order_status NOT IN ('Cancelled', 'RTO')
-- GROUP BY d.fiscal_quarter WITH ROLLUP;

-- Q6. Top 10 SKUs by net sales and by units; overlap
-- WITH sku_sales AS (                       -- 1. one row per SKU
--   SELECT f.sku, p.product_name, p.category,
--          SUM(f.net_amount) AS net_sales,
--          SUM(f.quantity)   AS units
--   FROM fact_order_line f
--   JOIN dim_product p USING (sku)
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')
--   GROUP BY f.sku, p.product_name, p.category
-- ),
-- ranked AS (                               -- 2. two rankings side by side
--   SELECT s.*,
--          RANK() OVER (ORDER BY net_sales DESC) AS rank_sales,
--          RANK() OVER (ORDER BY units     DESC) AS rank_units
--   FROM sku_sales s
-- )
-- SELECT sku, product_name, category,
--        ROUND(net_sales / 1e5, 2) AS net_lakh, units, rank_sales, rank_units,
--        (rank_sales <= 10 AND rank_units <= 10) AS in_both    -- 1 = in both lists
-- FROM ranked
-- WHERE rank_sales <= 10 OR rank_units <= 10                    -- 3. union of both top-10s
-- ORDER BY rank_sales;
-- Overlap count: SELECT SUM(in_both) over the same result = 4


-- Q7. Category net sales, gross margin and margin %
-- SELECT
--   p.category,
--   ROUND(SUM(f.net_amount) / 1e5, 2)                                                      AS net_sales_lakh,
--   ROUND(100 * SUM(f.net_amount) / SUM(SUM(f.net_amount)) OVER (), 1)                     AS sales_share_pct,
--   ROUND(SUM(f.net_amount - f.cost_amount) / 1e5, 2)                                      AS gross_margin_lakh,
--   ROUND(100 * SUM(f.net_amount - f.cost_amount)
--             / SUM(SUM(f.net_amount - f.cost_amount)) OVER (), 1)                         AS margin_share_pct,
--   ROUND(100 * SUM(f.net_amount - f.cost_amount)
--             / SUM(IF(f.cost_amount IS NOT NULL, f.net_amount, 0)), 1)                    AS margin_pct,
--   ROUND(SUM(IF(f.cost_amount IS NULL, f.net_amount, 0)) / 1e5, 2)                        AS sales_without_cost_lakh
-- FROM fact_order_line f
-- JOIN dim_product p USING (sku)
-- WHERE f.order_status NOT IN ('Cancelled', 'RTO')
-- GROUP BY p.category
-- ORDER BY gross_margin_lakh DESC;

-- Q9. Discount bands vs gross margin %
-- WITH banded AS (
--   SELECT f.net_amount, f.cost_amount, p.category,
--          CASE WHEN f.discount_pct = 0   THEN '0'
--               WHEN f.discount_pct <= 10 THEN '01-10'
--               WHEN f.discount_pct <= 20 THEN '11-20'
--               WHEN f.discount_pct <= 30 THEN '21-30'
--               WHEN f.discount_pct <= 40 THEN '31-40'
--               ELSE '41+' END AS discount_band
--   FROM fact_order_line f
--   JOIN dim_product p USING (sku)
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')
--     AND f.cost_amount IS NOT NULL               -- margin only where cost is known (Q1 trap)
-- )
-- SELECT discount_band,
--        COUNT(*)                                                   AS order_lines,
--        ROUND(SUM(net_amount) / 1e5, 2)                            AS net_sales_lakh,
--        ROUND(SUM(net_amount - cost_amount) / 1e5, 2)              AS gross_margin_lakh,
--        ROUND(100 * SUM(net_amount - cost_amount) / SUM(net_amount), 1) AS margin_pct
-- FROM banded
-- GROUP BY discount_band WITH ROLLUP;
-- -- Category view: GROUP BY category, discount_band



-- Q10. Pareto: share of net sales from the top 10% of customers
-- WITH customer_revenue AS (                       -- 1. one row per real PERSON
--   SELECT COALESCE(c.master_customer_id, f.customer_id) AS person_id,
--          SUM(f.net_amount)                             AS revenue,
--          COUNT(DISTINCT f.order_id)                    AS orders
--   FROM fact_order_line f
--   LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')
--     AND f.customer_id IS NOT NULL                       -- exclude guest checkouts
--   GROUP BY person_id
-- ),
-- deciles AS (                                      -- 2. split into 10 equal groups by revenue
--   SELECT cr.*, NTILE(10) OVER (ORDER BY revenue DESC) AS decile
--   FROM customer_revenue cr
-- )
-- SELECT decile,                                    -- 3. summarise each group
--        COUNT(*)                                                         AS customers,
--        ROUND(SUM(revenue) / 1e5, 2)                                     AS revenue_lakh,
--        ROUND(100 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1)          AS share_pct,
--        ROUND(100 * SUM(SUM(revenue)) OVER (ORDER BY decile)
--                  / SUM(SUM(revenue)) OVER (), 1)                         AS cumulative_pct,
--        ROUND(AVG(revenue))                                              AS avg_revenue_inr,
--        ROUND(AVG(orders), 1)                                            AS avg_orders
-- FROM deciles
-- GROUP BY decile
-- ORDER BY decile;


-- Q11. Loyalty tiers: customers, orders per customer, AOV, share of net sales
-- WITH person AS (                    -- every customer ID -> its real person and that person's tier
--   SELECT c.customer_id, c.master_customer_id, m.loyalty_tier
--   FROM dim_customer c
--   JOIN dim_customer m ON m.customer_id = c.master_customer_id
-- ),
-- sales AS (                          -- note: 'lines' is a reserved word in MySQL, so this CTE is 'sales'
--   SELECT COALESCE(p.master_customer_id, f.customer_id) AS person_id,
--          COALESCE(p.loyalty_tier, 'Not in CRM')         AS tier,
--          f.order_id, f.net_amount
--   FROM fact_order_line f
--   LEFT JOIN person p ON p.customer_id = f.customer_id
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')
--     AND f.customer_id IS NOT NULL                          -- exclude guests
-- )
-- SELECT tier,
--        COUNT(DISTINCT person_id)                                       AS customers,
--        COUNT(DISTINCT order_id)                                        AS orders,
--        ROUND(COUNT(DISTINCT order_id) / COUNT(DISTINCT person_id), 2)  AS orders_per_customer,
--        ROUND(SUM(net_amount) / COUNT(DISTINCT order_id))               AS aov_inr,
--        ROUND(SUM(net_amount) / COUNT(DISTINCT person_id))              AS revenue_per_customer,
--        ROUND(SUM(net_amount) / 1e5, 2)                                 AS net_sales_lakh,
--        ROUND(100 * SUM(net_amount) / SUM(SUM(net_amount)) OVER (), 1)  AS share_pct
-- FROM sales
-- GROUP BY tier
-- ORDER BY FIELD(tier, 'Platinum', 'Gold', 'Silver', 'None', 'Not in CRM');



-- Q12. Repeat purchase rate: % of customers with 2+ orders in the year
-- WITH per_customer AS (
--   SELECT COALESCE(c.master_customer_id, f.customer_id) AS person_id,   -- one real person (Day 2 dedupe)
--          COUNT(DISTINCT f.order_id)                    AS orders,
--          SUM(f.net_amount)                             AS revenue
--   FROM fact_order_line f
--   LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')
--     AND f.customer_id IS NOT NULL                                         -- guests excluded
--   GROUP BY person_id
-- )
-- SELECT COUNT(*)                                              AS customers,
--        SUM(orders >= 2)                                      AS repeat_customers,
--        ROUND(100 * SUM(orders >= 2) / COUNT(*), 1)           AS repeat_rate_pct,
--        ROUND(100 * SUM(IF(orders >= 2, revenue, 0)) / SUM(revenue), 1) AS repeat_revenue_share_pct
-- FROM per_customer;


-- Q13. New customers per month (month of FIRST order in FY 2025-26) by region
-- WITH customer_orders AS (
--   SELECT COALESCE(c.master_customer_id, f.customer_id) AS person_id,   -- one real person
--          f.order_id, f.order_date, f.region
--   FROM fact_order_line f
--   LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')
--     AND f.customer_id IS NOT NULL
-- ),
-- first_order AS (                                    -- number each person's orders by date; #1 = first
--   SELECT person_id, order_date, region,
--          ROW_NUMBER() OVER (PARTITION BY person_id ORDER BY order_date, order_id) AS rn
--   FROM customer_orders
-- )
-- SELECT DATE_FORMAT(order_date, '%Y-%m') AS first_order_month,
--        SUM(region = 'North') AS North,
--        SUM(region = 'South') AS South,
--        SUM(region = 'East')  AS East,
--        SUM(region = 'West')  AS West,
--        COUNT(*)              AS total_new
-- FROM first_order
-- WHERE rn = 1
-- GROUP BY first_order_month WITH ROLLUP;



-- Q14. Return rate by category (returned lines / delivered online lines) + top 2 reasons
-- WITH rate AS (                                       -- 1. return rate per category (online only)
--   SELECT p.category,
--          SUM(f.order_status IN ('Delivered', 'Returned'))           AS delivered_lines,  -- a returned item was delivered first
--          SUM(f.order_status = 'Returned')                           AS returned_lines,
--          SUM(IF(f.order_status = 'Returned', f.net_amount, 0))      AS returned_value
--   FROM fact_order_line f
--   JOIN dim_product p USING (sku)
--   WHERE f.channel IN ('Website', 'App')
--   GROUP BY p.category
-- ),
-- reasons AS (                                         -- 2. rank the reasons inside each category
--   SELECT p.category, r.return_reason, COUNT(*) AS n,
--          ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY COUNT(*) DESC, r.return_reason) AS rk,
--          SUM(COUNT(*))  OVER (PARTITION BY p.category)                                       AS category_returns
--   FROM fact_return r
--   JOIN dim_product p USING (sku)
--   GROUP BY p.category, r.return_reason
-- )
-- SELECT rt.category, rt.delivered_lines, rt.returned_lines,
--        ROUND(100 * rt.returned_lines / rt.delivered_lines, 1) AS return_rate_pct,
--        ROUND(rt.returned_value / 1e5, 2)                      AS returned_value_lakh,
--        MAX(CASE WHEN rs.rk = 1 THEN CONCAT(rs.return_reason, ' (', ROUND(100 * rs.n / rs.category_returns), '%)') END) AS reason_1,
--        MAX(CASE WHEN rs.rk = 2 THEN CONCAT(rs.return_reason, ' (', ROUND(100 * rs.n / rs.category_returns), '%)') END) AS reason_2
-- FROM rate rt
-- JOIN reasons rs USING (category)
-- GROUP BY rt.category, rt.delivered_lines, rt.returned_lines, rt.returned_value
-- ORDER BY return_rate_pct DESC;


-- Q15a. Return reasons by warehouse (share of each warehouse's returns)
-- SELECT warehouse,
--        COUNT(*) AS returns,
--        ROUND(100 * SUM(return_reason = 'Damaged in transit')      / COUNT(*), 1) AS damaged_pct,
--        ROUND(100 * SUM(return_reason = 'Size/fit issue')          / COUNT(*), 1) AS size_fit_pct,
--        ROUND(100 * SUM(return_reason = 'Quality not as expected') / COUNT(*), 1) AS quality_pct,
--        ROUND(100 * SUM(return_reason = 'Changed mind')            / COUNT(*), 1) AS changed_mind_pct,
--        ROUND(100 * SUM(return_reason = 'Wrong item delivered')    / COUNT(*), 1) AS wrong_item_pct,
--        ROUND(100 * SUM(return_reason = 'Late delivery')           / COUNT(*), 1) AS late_pct
-- FROM fact_return
-- GROUP BY warehouse WITH ROLLUP;

-- -- Q15b. Damage RATE per 100 delivered online lines, by region (fair comparison)

-- WITH delivered AS (
--   SELECT region, SUM(order_status IN ('Delivered', 'Returned')) AS delivered_lines
--   FROM fact_order_line
--   WHERE channel IN ('Website', 'App')
--   GROUP BY region
-- ),
-- damaged AS (
--   SELECT f.region,
--          SUM(r.return_reason = 'Damaged in transit')                         AS damaged_returns,
--          SUM(IF(r.return_reason = 'Damaged in transit', r.refund_amount, 0)) AS damaged_refunds
--   FROM fact_return r
--   JOIN fact_order_line f ON f.order_id = r.order_id AND f.line_no = 1   -- one row per order -> region
--   GROUP BY f.region
-- )
-- SELECT d.region, d.delivered_lines, m.damaged_returns,
--        ROUND(100 * m.damaged_returns / d.delivered_lines, 2) AS damaged_per_100_deliveries,
--        ROUND(m.damaged_refunds)                              AS damaged_refunds_inr
-- FROM delivered d JOIN damaged m USING (region);



-- Q16. Cancellation + RTO rate by payment mode (online orders only)
-- SELECT payment_mode,
--        COUNT(DISTINCT order_id)                                                              AS orders,
--        ROUND(SUM(net_amount) / 1e5, 2)                                                       AS placed_lakh,
--        ROUND(100 * SUM(IF(order_status = 'Cancelled', net_amount, 0)) / SUM(net_amount), 1)  AS cancelled_pct,
--        ROUND(100 * SUM(IF(order_status = 'RTO',       net_amount, 0)) / SUM(net_amount), 1)  AS rto_pct,
--        ROUND(100 * SUM(IF(order_status IN ('Cancelled', 'RTO'), net_amount, 0))
--                  / SUM(net_amount), 1)                                                       AS failed_pct,
--        ROUND(SUM(IF(order_status IN ('Cancelled', 'RTO'), net_amount, 0)) / 1e5, 2)          AS lost_net_sales_lakh
-- FROM fact_order_line
-- WHERE channel IN ('Website', 'App')          -- online only: stores take Cash/Card/UPI, no COD
-- GROUP BY payment_mode
-- ORDER BY failed_pct DESC;

-- -- COD vs all prepaid modes, to size the extra cost of COD
-- SELECT IF(payment_mode = 'COD', 'COD', 'Prepaid') AS payment_group,
--        ROUND(SUM(net_amount) / 1e5, 2)                                                       AS placed_lakh,
--        ROUND(100 * SUM(IF(order_status IN ('Cancelled', 'RTO'), net_amount, 0)) / SUM(net_amount), 2) AS failed_pct,
--        ROUND(SUM(IF(order_status IN ('Cancelled', 'RTO'), net_amount, 0)) / 1e5, 2)          AS lost_lakh
-- FROM fact_order_line
-- WHERE channel IN ('Website', 'App')
-- GROUP BY payment_group;



-- Q17. Average delivery days (online, delivered) by region and channel
-- WITH orders AS (                                   -- one row per ORDER, not per line
--   SELECT order_id, region, channel,
--          MIN(order_date)    AS order_date,
--          MAX(delivery_date) AS delivery_date         -- order complete when the last item arrives
--   FROM fact_order_line
--   WHERE channel IN ('Website', 'App')
--     AND order_status IN ('Delivered', 'Returned')    -- reached the customer
--     AND delivery_date >= order_date                  -- DQ-52: skip impossible 'delivered before ordered'
--   GROUP BY order_id, region, channel
-- )
-- SELECT region,
--        ROUND(AVG(DATEDIFF(delivery_date, order_date)), 2)                               AS avg_days_online,
--        ROUND(AVG(IF(channel = 'Website', DATEDIFF(delivery_date, order_date), NULL)), 2) AS website_days,
--        ROUND(AVG(IF(channel = 'App',     DATEDIFF(delivery_date, order_date), NULL)), 2) AS app_days,
--        ROUND(100 * SUM(DATEDIFF(delivery_date, order_date) > 7) / COUNT(*), 1)          AS pct_over_7_days,
--        MAX(DATEDIFF(delivery_date, order_date))                                         AS max_days,
--        COUNT(*)                                                                         AS orders
-- FROM orders
-- GROUP BY region WITH ROLLUP;



-- Q18. Refunds as % of net sales by region
-- WITH amounts AS (                                  -- sales and refunds in one list (same pattern as Q4)
--   SELECT region, net_amount AS sales, 0 AS refund
--   FROM fact_order_line
--   WHERE order_status NOT IN ('Cancelled', 'RTO')
--   UNION ALL
--   SELECT f.region, 0, r.refund_amount
--   FROM fact_return r
--   JOIN fact_order_line f ON f.order_id = r.order_id AND f.line_no = 1   -- one row per order -> region
-- )
-- SELECT region,
--        ROUND(SUM(sales)  / 1e5, 2)            AS net_sales_lakh,
--        ROUND(SUM(refund) / 1e5, 2)            AS refunds_lakh,
--        ROUND(100 * SUM(refund) / SUM(sales), 2) AS refund_pct_of_sales
-- FROM amounts
-- GROUP BY region WITH ROLLUP;


-- Q19. Month-over-month growth (LAG) and 3-month moving average
-- WITH monthly AS (
--   SELECT d.month_start, SUM(f.net_amount) AS net_sales
--   FROM fact_order_line f
--   JOIN dim_date d ON d.date_key = f.order_date
--   WHERE f.order_status NOT IN ('Cancelled', 'RTO')
--   GROUP BY d.month_start
-- )
-- SELECT DATE_FORMAT(month_start, '%b-%y')                                    AS month,
--        ROUND(net_sales / 1e5, 2)                                            AS net_sales_lakh,
--        ROUND(LAG(net_sales) OVER w / 1e5, 2)                                AS prev_month_lakh,
--        ROUND(100 * (net_sales / LAG(net_sales) OVER w - 1), 1)              AS mom_growth_pct,
--        ROUND(AVG(net_sales) OVER (ORDER BY month_start
--                                   ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) / 1e5, 2) AS moving_avg_3m_lakh
-- FROM monthly
-- WINDOW w AS (ORDER BY month_start)                 -- named window, reused by both LAG() calls
-- ORDER BY month_start;


-- Q20. RFM segmentation (as of 31-Mar-2026)
WITH base AS (                                              -- 1. raw R, F, M per real person
  SELECT COALESCE(c.master_customer_id, f.customer_id)  AS person_id,
         DATEDIFF('2026-03-31', MAX(f.order_date))      AS recency_days,   -- days since last order
         COUNT(DISTINCT f.order_id)                     AS frequency,      -- orders in the year
         SUM(f.net_amount)                              AS monetary        -- net spend
  FROM fact_order_line f
  LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
  WHERE f.order_status NOT IN ('Cancelled', 'RTO')
    AND f.customer_id IS NOT NULL
  GROUP BY person_id
),
scored AS (                                                 -- 2. score 1 (worst) .. 5 (best) each
  SELECT base.*,
         NTILE(5) OVER (ORDER BY recency_days DESC)   AS r,  -- most recent -> 5
         NTILE(5) OVER (ORDER BY frequency, monetary) AS f,  -- most orders -> 5 (spend breaks ties)
         NTILE(5) OVER (ORDER BY monetary)            AS m   -- highest spend -> 5
  FROM base
),
segmented AS (                                              -- 3. business labels (first match wins)
  SELECT scored.*,
         CASE WHEN r >= 4 AND f >= 4 AND m >= 4 THEN 'Champions'
              WHEN r >= 3 AND f >= 4             THEN 'Loyal'
              WHEN r >= 4 AND f <= 2             THEN 'New / promising'
              WHEN r <= 2 AND f >= 4             THEN 'At risk (high value)'
              WHEN r <= 2 AND f <= 2             THEN 'Lost'
              WHEN r <= 2                        THEN 'Hibernating'
              ELSE 'Need attention' END AS segment
  FROM scored
)
SELECT segment,
       COUNT(*)                                                 AS customers,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)          AS pct_customers,
       ROUND(AVG(recency_days))                                 AS avg_recency_days,
       ROUND(AVG(frequency), 1)                                 AS avg_orders,
       ROUND(AVG(monetary))                                     AS avg_spend_inr,
       ROUND(SUM(monetary) / 1e5, 2)                            AS revenue_lakh,
       ROUND(100 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS pct_revenue
FROM segmented
GROUP BY segment
ORDER BY revenue_lakh DESC;