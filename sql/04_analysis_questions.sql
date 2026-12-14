/* ============================================================================
   KartNova Retail Analytics  |  04_analysis_questions.sql
   ----------------------------------------------------------------------------
   18 core questions + 2 stretch. For each one:
     1) write the query below the question,
     2) paste a one-line INSIGHT with a number as a comment,
     3) note any Copilot help in docs/05_Copilot_Prompt_Log.md.
   Definitions are in docs/01_Project_Brief.md (net sales excludes Cancelled and RTO).
   ========================================================================== */

USE kartnova;

/* Shared definitions (same in every query and on the dashboard):
   - Net sales   = net_amount of lines NOT IN ('Cancelled','RTO')   (before refunds)
   - Margin %    = SUM(net - cost) / SUM(net where cost is known)   (3 SKUs have no cost - DQ-39)
   - One person  = COALESCE(master_customer_id, customer_id)        (duplicate registrations merged - DQ-29)
   - Online      = channel IN ('Website','App')                     (stores have no returns / COD)            */

/* ===== A. SALES PERFORMANCE ================================================ */

-- Q1. Headline KPIs for FY 2025-26: net sales (Rs lakh), orders, AOV, units, gross margin %.
--     Margin only on lines with a known cost: the kit's version gives 23.8 % because SUM() skips NULL costs.
SELECT
  ROUND(SUM(net_amount) / 1e5, 2)                                                       AS net_sales_lakh,
  COUNT(DISTINCT order_id)                                                              AS orders,
  ROUND(SUM(net_amount) / COUNT(DISTINCT order_id), 0)                                  AS aov_inr,
  SUM(quantity)                                                                         AS units,
  ROUND(100 * SUM(net_amount - cost_amount) / SUM(IF(cost_amount IS NOT NULL, net_amount, 0)), 1) AS gross_margin_pct
FROM fact_order_line
WHERE order_status NOT IN ('Cancelled', 'RTO');
-- INSIGHT: Rs 468.75 L net sales from 14,141 orders (AOV Rs 3,315, 32,092 units) at 19.7 % gross margin
--          (23.8 % if the 3 SKUs without cost are wrongly counted as cost-free).

-- Q2. Monthly net sales trend. Which month peaked, and by how much did it beat the average month?
WITH monthly AS (
  SELECT d.month_start, SUM(f.net_amount) AS net
  FROM fact_order_line f
  JOIN dim_date d ON d.date_key = f.order_date
  WHERE f.order_status NOT IN ('Cancelled', 'RTO')
  GROUP BY d.month_start
)
SELECT month_start,
       ROUND(net / 1e5, 2)                           AS net_sales_lakh,
       ROUND(AVG(net) OVER () / 1e5, 2)              AS avg_month_lakh,
       ROUND(net / AVG(net) OVER (), 2)              AS x_average,
       RANK() OVER (ORDER BY net DESC)               AS rnk
FROM monthly
ORDER BY month_start;
-- INSIGHT: October 2025 peaked at Rs 68.70 L, 1.76x the average month (Rs 39.06 L); Oct-Jan = 43 % of the year.

-- Q3. Net sales by region, H1 (Apr-Sep) vs H2 (Oct-Mar). Which region grew fastest?
SELECT region,
       ROUND(SUM(CASE WHEN order_date <  '2025-10-01' THEN net_amount END) / 1e5, 2) AS h1_lakh,
       ROUND(SUM(CASE WHEN order_date >= '2025-10-01' THEN net_amount END) / 1e5, 2) AS h2_lakh,
       ROUND(100 * (SUM(CASE WHEN order_date >= '2025-10-01' THEN net_amount END)
                  / SUM(CASE WHEN order_date <  '2025-10-01' THEN net_amount END) - 1), 1) AS growth_pct
FROM fact_order_line
WHERE order_status NOT IN ('Cancelled', 'RTO')
GROUP BY region WITH ROLLUP;
-- INSIGHT: East grew fastest, +74.8 % H2 vs H1 (Rs 24.7 L -> 43.2 L); company +39.9 %; North slowest at +17.8 %.

-- Q4. Target vs actual by region and month: achievement % using net sales AFTER refunds.
--     Sales (+) and refunds (-) in one list; refunds credited to the ORDER month via line 1 of the order.
WITH actuals AS (
  SELECT region, DATE_FORMAT(order_date, '%Y-%m-01') AS month_start, net_amount AS amount
  FROM fact_order_line WHERE order_status NOT IN ('Cancelled', 'RTO')
  UNION ALL
  SELECT f.region, DATE_FORMAT(f.order_date, '%Y-%m-01'), -r.refund_amount
  FROM fact_return r JOIN fact_order_line f ON f.order_id = r.order_id AND f.line_no = 1
),
monthly AS (
  SELECT t.region, t.month_start, t.target_inr, COALESCE(SUM(a.amount), 0) AS actual
  FROM fact_target t
  LEFT JOIN actuals a ON a.region = t.region AND a.month_start = t.month_start
  GROUP BY t.region, t.month_start, t.target_inr
)
SELECT region,
       ROUND(SUM(target_inr) / 1e5, 2)               AS fy_target_lakh,
       ROUND(SUM(actual) / 1e5, 2)                   AS fy_actual_lakh,
       ROUND(100 * SUM(actual) / SUM(target_inr), 1) AS fy_achievement_pct,
       SUM(actual < target_inr)                      AS months_missed,
       ROUND(MIN(100 * actual / target_inr), 1)      AS worst_month_pct
FROM monthly
GROUP BY region WITH ROLLUP;
-- INSIGHT: North missed target in all 12 months (90.3 % for the year, worst 77 % in May); East beat it every month
--          (108.1 %); company Rs 438.4 L vs Rs 442.2 L target = 99.1 %.

-- Q5. Channel mix (% of net sales) by fiscal quarter. Is the App growing?
SELECT d.fiscal_quarter,
       ROUND(100 * SUM(CASE WHEN f.channel = 'App'     THEN f.net_amount END) / SUM(f.net_amount), 1) AS app_pct,
       ROUND(100 * SUM(CASE WHEN f.channel = 'Website' THEN f.net_amount END) / SUM(f.net_amount), 1) AS website_pct,
       ROUND(100 * SUM(CASE WHEN f.channel = 'Store'   THEN f.net_amount END) / SUM(f.net_amount), 1) AS store_pct
FROM fact_order_line f
JOIN dim_date d ON d.date_key = f.order_date
WHERE f.order_status NOT IN ('Cancelled', 'RTO')
GROUP BY d.fiscal_quarter WITH ROLLUP;
-- INSIGHT: Yes - App share rose from 33.0 % (Q1) to 43.6 % (Q4), overtaking Website in Q2; East moved fastest (+17 pts).

/* ===== B. PRODUCTS, DISCOUNTS & MARGIN ===================================== */

-- Q6. Top 10 SKUs by net sales, and top 10 by units. How many appear in both lists?
WITH sku_sales AS (
  SELECT f.sku, p.product_name, p.category, SUM(f.net_amount) AS net_sales, SUM(f.quantity) AS units
  FROM fact_order_line f JOIN dim_product p USING (sku)
  WHERE f.order_status NOT IN ('Cancelled', 'RTO')
  GROUP BY f.sku, p.product_name, p.category
),
ranked AS (
  SELECT s.*, RANK() OVER (ORDER BY net_sales DESC) AS rank_sales, RANK() OVER (ORDER BY units DESC) AS rank_units
  FROM sku_sales s
)
SELECT sku, product_name, category, ROUND(net_sales / 1e5, 2) AS net_lakh, units, rank_sales, rank_units,
       (rank_sales <= 10 AND rank_units <= 10) AS in_both
FROM ranked
WHERE rank_sales <= 10 OR rank_units <= 10
ORDER BY rank_sales;
-- INSIGHT: 4 SKUs are in both lists (smartwatch, women's jeans, blazer, sandwich maker); Zentro A15 256GB alone
--          = Rs 34 L (7 % of sales) from only 170 units; top 10 SKUs = 31.9 % of sales.

-- Q7. Category net sales, gross margin and margin %. Where do we actually make money?
SELECT p.category,
       ROUND(SUM(f.net_amount) / 1e5, 2)                                                AS net_sales_lakh,
       ROUND(100 * SUM(f.net_amount) / SUM(SUM(f.net_amount)) OVER (), 1)               AS sales_share_pct,
       ROUND(SUM(f.net_amount - f.cost_amount) / 1e5, 2)                                AS gross_margin_lakh,
       ROUND(100 * SUM(f.net_amount - f.cost_amount)
                 / SUM(SUM(f.net_amount - f.cost_amount)) OVER (), 1)                   AS margin_share_pct,
       ROUND(100 * SUM(f.net_amount - f.cost_amount)
                 / SUM(IF(f.cost_amount IS NOT NULL, f.net_amount, 0)), 1)              AS margin_pct
FROM fact_order_line f JOIN dim_product p USING (sku)
WHERE f.order_status NOT IN ('Cancelled', 'RTO')
GROUP BY p.category
ORDER BY gross_margin_lakh DESC;
-- INSIGHT: Fashion = 21.6 % of sales but 45.6 % of gross margin (41.4 %); Electronics = 39.5 % of sales at only 4.1 % margin.

-- Q8. Order lines sold BELOW cost (net_amount < cost_amount): count and loss by category and month.
SELECT p.category, COUNT(*) AS lines_below_cost, ROUND(SUM(f.cost_amount - f.net_amount)) AS loss_inr,
       ROUND(AVG(f.discount_pct), 1) AS avg_discount_pct
FROM fact_order_line f JOIN dim_product p USING (sku)
WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.net_amount < f.cost_amount
GROUP BY p.category WITH ROLLUP;

SELECT DATE_FORMAT(order_date, '%Y-%m') AS month, COUNT(*) AS lines_below_cost,
       ROUND(SUM(cost_amount - net_amount)) AS loss_inr, ROUND(AVG(discount_pct), 1) AS avg_discount_pct
FROM fact_order_line
WHERE order_status NOT IN ('Cancelled', 'RTO') AND net_amount < cost_amount
GROUP BY month WITH ROLLUP;
-- INSIGHT: 2,255 lines sold below cost = Rs 5.83 L loss; Electronics 85 % of it (1 in 3 electronics lines);
--          October alone Rs 3.07 L (53 %).

-- Q9. Discount bands (0, 1-10, 11-20, 21-30, 31-40, 41+) vs gross margin %. Where does margin turn negative?
WITH banded AS (
  SELECT f.net_amount, f.cost_amount, p.category,
         CASE WHEN f.discount_pct = 0 THEN '0'   WHEN f.discount_pct <= 10 THEN '01-10'
              WHEN f.discount_pct <= 20 THEN '11-20' WHEN f.discount_pct <= 30 THEN '21-30'
              WHEN f.discount_pct <= 40 THEN '31-40' ELSE '41+' END AS discount_band
  FROM fact_order_line f JOIN dim_product p USING (sku)
  WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.cost_amount IS NOT NULL
)
SELECT discount_band, COUNT(*) AS order_lines,
       ROUND(SUM(net_amount) / 1e5, 2)                                 AS net_sales_lakh,
       ROUND(100 * SUM(net_amount - cost_amount) / SUM(net_amount), 1) AS margin_pct
FROM banded
GROUP BY discount_band WITH ROLLUP;
-- INSIGHT: Margin turns negative at 21-30 % discount (-1.8 %), -34 % above 40 %; Electronics and Grocery already
--          lose money at 11-20 %, Beauty never does.

/* ===== C. CUSTOMERS ======================================================== */

-- Q10. Pareto: what share of net sales comes from the top 10% of customers?
WITH customer_revenue AS (
  SELECT COALESCE(c.master_customer_id, f.customer_id) AS person_id,
         SUM(f.net_amount) AS revenue, COUNT(DISTINCT f.order_id) AS orders
  FROM fact_order_line f LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
  WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.customer_id IS NOT NULL
  GROUP BY person_id
),
deciles AS (SELECT cr.*, NTILE(10) OVER (ORDER BY revenue DESC) AS decile FROM customer_revenue cr)
SELECT decile, COUNT(*) AS customers,
       ROUND(SUM(revenue) / 1e5, 2)                                                   AS revenue_lakh,
       ROUND(100 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1)                       AS share_pct,
       ROUND(100 * SUM(SUM(revenue)) OVER (ORDER BY decile) / SUM(SUM(revenue)) OVER (), 1) AS cumulative_pct,
       ROUND(AVG(orders), 1)                                                          AS avg_orders
FROM deciles GROUP BY decile ORDER BY decile;
-- INSIGHT: Top 10 % (479 people) = 41.9 % of customer sales (Rs 190 L, 7.9 orders each); 80 % comes from the top 38 %.

-- Q11. Loyalty tiers: customers, orders per customer, AOV and share of net sales per tier.
WITH person AS (
  SELECT c.customer_id, c.master_customer_id, m.loyalty_tier
  FROM dim_customer c JOIN dim_customer m ON m.customer_id = c.master_customer_id
),
sales AS (                                        -- 'lines' is a reserved word in MySQL
  SELECT COALESCE(p.master_customer_id, f.customer_id) AS person_id,
         COALESCE(p.loyalty_tier, 'Not in CRM') AS tier, f.order_id, f.net_amount
  FROM fact_order_line f LEFT JOIN person p ON p.customer_id = f.customer_id
  WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.customer_id IS NOT NULL
)
SELECT tier, COUNT(DISTINCT person_id) AS customers,
       ROUND(COUNT(DISTINCT order_id) / COUNT(DISTINCT person_id), 2) AS orders_per_customer,
       ROUND(SUM(net_amount) / COUNT(DISTINCT order_id))              AS aov_inr,
       ROUND(SUM(net_amount) / COUNT(DISTINCT person_id))             AS revenue_per_customer,
       ROUND(100 * SUM(net_amount) / SUM(SUM(net_amount)) OVER (), 1) AS share_pct
FROM sales GROUP BY tier
ORDER BY FIELD(tier, 'Platinum', 'Gold', 'Silver', 'None', 'Not in CRM');
-- INSIGHT: Platinum customers order 7.5x a year vs 1.9 for non-members (Rs 23,654 vs 6,361 each); AOV is flat
--          (~Rs 3,200-3,400), so loyalty drives frequency, not basket size.

-- Q12. Repeat purchase rate: % of customers with 2+ orders in the year.
WITH per_customer AS (
  SELECT COALESCE(c.master_customer_id, f.customer_id) AS person_id,
         COUNT(DISTINCT f.order_id) AS orders, SUM(f.net_amount) AS revenue
  FROM fact_order_line f LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
  WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.customer_id IS NOT NULL
  GROUP BY person_id
)
SELECT COUNT(*) AS customers, SUM(orders >= 2) AS repeat_customers,
       ROUND(100 * SUM(orders >= 2) / COUNT(*), 1)                     AS repeat_rate_pct,
       ROUND(100 * SUM(IF(orders >= 2, revenue, 0)) / SUM(revenue), 1) AS repeat_revenue_share_pct
FROM per_customer;
-- INSIGHT: 61.9 % of customers (2,962 of 4,782) ordered 2+ times and bring 86.9 % of sales; 1,820 bought only once.

-- Q13. New customers per month (month of FIRST order) by region.
WITH customer_orders AS (
  SELECT COALESCE(c.master_customer_id, f.customer_id) AS person_id, f.order_id, f.order_date, f.region
  FROM fact_order_line f LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
  WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.customer_id IS NOT NULL
),
first_order AS (
  SELECT person_id, order_date, region,
         ROW_NUMBER() OVER (PARTITION BY person_id ORDER BY order_date, order_id) AS rn
  FROM customer_orders
)
SELECT DATE_FORMAT(order_date, '%Y-%m') AS first_order_month,
       SUM(region = 'North') AS North, SUM(region = 'South') AS South,
       SUM(region = 'East')  AS East,  SUM(region = 'West')  AS West, COUNT(*) AS total_new
FROM first_order WHERE rn = 1
GROUP BY first_order_month WITH ROLLUP;
-- INSIGHT: 774 first-time buyers in Apr falling to 178 in Feb, with an October spike (551); only 1,062 of the 4,782
--          signed up in FY 25-26. East kept 87 % of its H1 pace in H2, North only 50 %.

/* ===== D. RETURNS, DELIVERY & PAYMENTS ===================================== */

-- Q14. Return rate by category (returned lines / delivered online lines) and the top 2 reasons per category.
WITH rate AS (
  SELECT p.category,
         SUM(f.order_status IN ('Delivered', 'Returned')) AS delivered_lines,
         SUM(f.order_status = 'Returned')                 AS returned_lines
  FROM fact_order_line f JOIN dim_product p USING (sku)
  WHERE f.channel IN ('Website', 'App')
  GROUP BY p.category
),
reasons AS (
  SELECT p.category, r.return_reason, COUNT(*) AS n,
         ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY COUNT(*) DESC, r.return_reason) AS rk,
         SUM(COUNT(*)) OVER (PARTITION BY p.category) AS category_returns
  FROM fact_return r JOIN dim_product p USING (sku)
  GROUP BY p.category, r.return_reason
)
SELECT rt.category, rt.delivered_lines, rt.returned_lines,
       ROUND(100 * rt.returned_lines / rt.delivered_lines, 1) AS return_rate_pct,
       MAX(CASE WHEN rs.rk = 1 THEN CONCAT(rs.return_reason, ' (', ROUND(100 * rs.n / rs.category_returns), '%)') END) AS reason_1,
       MAX(CASE WHEN rs.rk = 2 THEN CONCAT(rs.return_reason, ' (', ROUND(100 * rs.n / rs.category_returns), '%)') END) AS reason_2
FROM rate rt JOIN reasons rs USING (category)
GROUP BY rt.category, rt.delivered_lines, rt.returned_lines
ORDER BY return_rate_pct DESC;
-- INSIGHT: 7.9 % of delivered online lines are returned; Fashion 19.6 % (61 % size/fit); 'Damaged in transit' is a
--          top-2 reason in 5 of 8 categories.

-- Q15. Return reasons by warehouse. Is 'Damaged in transit' really worse in the East? By how much?
SELECT warehouse, COUNT(*) AS returns,
       ROUND(100 * SUM(return_reason = 'Damaged in transit')      / COUNT(*), 1) AS damaged_pct,
       ROUND(100 * SUM(return_reason = 'Size/fit issue')          / COUNT(*), 1) AS size_fit_pct,
       ROUND(100 * SUM(return_reason = 'Quality not as expected') / COUNT(*), 1) AS quality_pct,
       ROUND(100 * SUM(return_reason = 'Changed mind')            / COUNT(*), 1) AS changed_mind_pct,
       ROUND(100 * SUM(return_reason = 'Wrong item delivered')    / COUNT(*), 1) AS wrong_item_pct,
       ROUND(100 * SUM(return_reason = 'Late delivery')           / COUNT(*), 1) AS late_pct
FROM fact_return GROUP BY warehouse WITH ROLLUP;

WITH delivered AS (
  SELECT region, SUM(order_status IN ('Delivered', 'Returned')) AS delivered_lines
  FROM fact_order_line WHERE channel IN ('Website', 'App') GROUP BY region
),
damaged AS (
  SELECT f.region, SUM(r.return_reason = 'Damaged in transit') AS damaged_returns,
         SUM(IF(r.return_reason = 'Damaged in transit', r.refund_amount, 0)) AS damaged_refunds
  FROM fact_return r JOIN fact_order_line f ON f.order_id = r.order_id AND f.line_no = 1
  GROUP BY f.region
)
SELECT d.region, d.delivered_lines, m.damaged_returns,
       ROUND(100 * m.damaged_returns / d.delivered_lines, 2) AS damaged_per_100_deliveries,
       ROUND(m.damaged_refunds) AS damaged_refunds_inr
FROM delivered d JOIN damaged m USING (region);
-- INSIGHT: Yes - East has 3.41 damaged returns per 100 online deliveries vs ~0.93 elsewhere (3.6x), 29.8 % of WH-KOL
--          returns vs 12-13 %; same category mix, so it is logistics (~Rs 1.8 L excess refunds).

-- Q16. Cancellation + RTO rate by payment mode (online orders only). What does COD cost in lost net sales?
SELECT payment_mode, COUNT(DISTINCT order_id) AS orders,
       ROUND(SUM(net_amount) / 1e5, 2)                                                            AS placed_lakh,
       ROUND(100 * SUM(IF(order_status = 'Cancelled', net_amount, 0)) / SUM(net_amount), 1)       AS cancelled_pct,
       ROUND(100 * SUM(IF(order_status = 'RTO', net_amount, 0)) / SUM(net_amount), 1)             AS rto_pct,
       ROUND(100 * SUM(IF(order_status IN ('Cancelled', 'RTO'), net_amount, 0)) / SUM(net_amount), 1) AS failed_pct,
       ROUND(SUM(IF(order_status IN ('Cancelled', 'RTO'), net_amount, 0)) / 1e5, 2)               AS lost_lakh
FROM fact_order_line
WHERE channel IN ('Website', 'App')
GROUP BY payment_mode ORDER BY failed_pct DESC;
-- INSIGHT: COD loses 20.1 % of its value (RTO 10.9 %) vs 4.3 % for prepaid; Rs 12.87 L lost, ~Rs 10.1 L more than
--          if COD failed at the prepaid rate.

-- Q17. Average delivery days (online, delivered) by region and channel. Which region is slowest?
WITH orders AS (
  SELECT order_id, region, channel, MIN(order_date) AS order_date, MAX(delivery_date) AS delivery_date
  FROM fact_order_line
  WHERE channel IN ('Website', 'App') AND order_status IN ('Delivered', 'Returned')
    AND delivery_date >= order_date                                   -- DQ-52
  GROUP BY order_id, region, channel
)
SELECT region,
       ROUND(AVG(DATEDIFF(delivery_date, order_date)), 2)                               AS avg_days,
       ROUND(AVG(IF(channel = 'Website', DATEDIFF(delivery_date, order_date), NULL)), 2) AS website_days,
       ROUND(AVG(IF(channel = 'App',     DATEDIFF(delivery_date, order_date), NULL)), 2) AS app_days,
       ROUND(100 * SUM(DATEDIFF(delivery_date, order_date) > 7) / COUNT(*), 1)          AS pct_over_7_days
FROM orders GROUP BY region WITH ROLLUP;
-- INSIGHT: East is slowest at 6.1 days vs 4.1 elsewhere (+49 %), and 23.6 % of East orders take over a week (0 % elsewhere).

-- Q18. Refunds as % of net sales by region.
WITH amounts AS (
  SELECT region, net_amount AS sales, 0 AS refund FROM fact_order_line WHERE order_status NOT IN ('Cancelled', 'RTO')
  UNION ALL
  SELECT f.region, 0, r.refund_amount
  FROM fact_return r JOIN fact_order_line f ON f.order_id = r.order_id AND f.line_no = 1
)
SELECT region, ROUND(SUM(sales) / 1e5, 2) AS net_sales_lakh, ROUND(SUM(refund) / 1e5, 2) AS refunds_lakh,
       ROUND(100 * SUM(refund) / SUM(sales), 2) AS refund_pct
FROM amounts GROUP BY region WITH ROLLUP;
-- INSIGHT: East refunds 10.3 % of net sales vs 5.2-6.8 % elsewhere (company 6.5 %); damage is its #1 refund reason.

/* ===== E. STRETCH ========================================================== */

-- Q19. Month-over-month growth % with LAG() and a 3-month moving average.
WITH monthly AS (
  SELECT d.month_start, SUM(f.net_amount) AS net
  FROM fact_order_line f JOIN dim_date d ON d.date_key = f.order_date
  WHERE f.order_status NOT IN ('Cancelled', 'RTO')
  GROUP BY d.month_start
)
SELECT month_start, ROUND(net / 1e5, 2) AS net_lakh,
       ROUND(100 * (net / LAG(net) OVER w - 1), 1) AS mom_growth_pct,
       ROUND(AVG(net) OVER (ORDER BY month_start ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) / 1e5, 2) AS moving_avg_3m_lakh
FROM monthly
WINDOW w AS (ORDER BY month_start)
ORDER BY month_start;
-- INSIGHT: +107 % into October and -31.5 % out of it; the 3-month average rose from ~Rs 29 L (Q1) to a Rs 52.5 L peak
--          in December and ends at Rs 38.6 L - March is 24 % above April.

-- Q20. RFM segmentation (as of 31-Mar-2026), NTILE(5) each, labelled segments.
WITH base AS (
  SELECT COALESCE(c.master_customer_id, f.customer_id) AS person_id,
         DATEDIFF('2026-03-31', MAX(f.order_date)) AS recency_days,
         COUNT(DISTINCT f.order_id) AS frequency, SUM(f.net_amount) AS monetary
  FROM fact_order_line f LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
  WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.customer_id IS NOT NULL
  GROUP BY person_id
),
scored AS (
  SELECT base.*,
         NTILE(5) OVER (ORDER BY recency_days DESC)   AS r,
         NTILE(5) OVER (ORDER BY frequency, monetary) AS f,
         NTILE(5) OVER (ORDER BY monetary)            AS m
  FROM base
),
segmented AS (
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
SELECT segment, COUNT(*) AS customers,
       ROUND(AVG(recency_days)) AS avg_recency_days, ROUND(AVG(frequency), 1) AS avg_orders,
       ROUND(SUM(monetary) / 1e5, 2) AS revenue_lakh,
       ROUND(100 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS pct_revenue
FROM segmented GROUP BY segment ORDER BY revenue_lakh DESC;
-- INSIGHT: 885 Champions = 46.1 % of customer sales; 379 'At risk' customers (Rs 53.8 L last year) have not ordered
--          for ~173 days - the biggest win-back opportunity.
