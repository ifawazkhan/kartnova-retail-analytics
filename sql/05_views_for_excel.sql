/* ============================================================================
   KartNova Retail Analytics  |  05_views_for_excel.sql
   ----------------------------------------------------------------------------
   Views are the hand-over point to Excel. Excel never sees staging tables.
   Export each view: run SELECT * FROM <view>; in Workbench > result grid >
   Export (disk icon) > CSV > save to outputs/cleaned_data/<view>.csv
   Then load the CSVs in Excel with Data > Get Data > From Text/CSV (or From Folder).
   ========================================================================== */

USE kartnova;

-- WORKED EXAMPLE: one wide row per order line - the main pivot source for the dashboard.
CREATE OR REPLACE VIEW vw_sales_lines AS
SELECT
  f.order_id,
  f.line_no,
  f.order_date,
  d.month_start,
  d.month_name,
  d.fiscal_month,
  d.fiscal_quarter,
  f.region,
  f.store_code,
  s.store_type,
  f.channel,
  f.payment_mode,
  f.order_status,
  f.sku,
  p.product_name,
  p.category,
  p.sub_category,
  p.brand,
  f.customer_id,
  c.master_customer_id,
  c.loyalty_tier,
  f.quantity,
  f.unit_price,
  f.discount_pct,
  f.gross_amount,
  f.net_amount,
  f.cost_amount,
  f.net_amount - f.cost_amount                                 AS gross_margin,
  CASE WHEN f.order_status IN ('Cancelled', 'RTO') THEN 0 ELSE 1 END AS counts_as_sale,
  DATEDIFF(f.delivery_date, f.order_date)                      AS delivery_days
FROM fact_order_line AS f
JOIN dim_date        AS d ON d.date_key = f.order_date
LEFT JOIN dim_store    AS s ON s.store_code = f.store_code
LEFT JOIN dim_product  AS p ON p.sku = f.sku
LEFT JOIN dim_customer AS c ON c.customer_id = f.customer_id;

-- vw_region_month_target: 48 rows (4 regions x 12 months). Refunds credited to the ORDER month (same rule as Q4).
CREATE OR REPLACE VIEW vw_region_month_target AS
WITH actuals AS (
  SELECT region, DATE_FORMAT(order_date, '%Y-%m-01') AS month_start, net_amount AS sales, 0 AS refund
  FROM fact_order_line WHERE order_status NOT IN ('Cancelled', 'RTO')
  UNION ALL
  SELECT f.region, DATE_FORMAT(f.order_date, '%Y-%m-01'), 0, r.refund_amount
  FROM fact_return r JOIN fact_order_line f ON f.order_id = r.order_id AND f.line_no = 1   -- one row per order
)
SELECT t.region,
       t.month_start,
       DATE_FORMAT(t.month_start, '%b-%y')                                          AS month_label,
       ROUND(COALESCE(SUM(a.sales), 0), 2)                                          AS net_sales_inr,
       ROUND(COALESCE(SUM(a.refund), 0), 2)                                         AS refunds_inr,
       ROUND(COALESCE(SUM(a.sales), 0) - COALESCE(SUM(a.refund), 0), 2)             AS net_after_refunds_inr,
       t.target_inr,
       ROUND(100 * (COALESCE(SUM(a.sales), 0) - COALESCE(SUM(a.refund), 0)) / t.target_inr, 1) AS achievement_pct
FROM fact_target t
LEFT JOIN actuals a ON a.region = t.region AND a.month_start = t.month_start
GROUP BY t.region, t.month_start, t.target_inr;

-- vw_returns_detail: one row per return (1,383). Region / channel / order month come from line 1 of the order.
CREATE OR REPLACE VIEW vw_returns_detail AS
SELECT r.return_id,
       r.return_date,
       r.order_id,
       DATE_FORMAT(f.order_date, '%Y-%m-01')  AS order_month,
       f.region,
       f.channel,
       r.warehouse,
       r.sku,
       p.category,
       r.return_reason,
       r.item_condition,
       r.refund_amount
FROM fact_return r
JOIN fact_order_line f ON f.order_id = r.order_id AND f.line_no = 1
LEFT JOIN dim_product p ON p.sku = r.sku;

-- vw_customer_summary: one row per real person (master_customer_id; guests excluded), with the Q20 RFM segment.
CREATE OR REPLACE VIEW vw_customer_summary AS
WITH base AS (
  SELECT COALESCE(c.master_customer_id, f.customer_id)  AS master_customer_id,
         MIN(f.order_date)                              AS first_order_date,
         MAX(f.order_date)                              AS last_order_date,
         COUNT(DISTINCT f.order_id)                     AS orders,
         SUM(f.net_amount)                              AS net_sales
  FROM fact_order_line f
  LEFT JOIN dim_customer c ON c.customer_id = f.customer_id
  WHERE f.order_status NOT IN ('Cancelled', 'RTO') AND f.customer_id IS NOT NULL
  GROUP BY COALESCE(c.master_customer_id, f.customer_id)
),
scored AS (
  SELECT base.*,
         DATEDIFF('2026-03-31', last_order_date)                          AS recency_days,
         NTILE(5) OVER (ORDER BY DATEDIFF('2026-03-31', last_order_date) DESC) AS r,
         NTILE(5) OVER (ORDER BY orders, net_sales)                       AS f,
         NTILE(5) OVER (ORDER BY net_sales)                               AS m
  FROM base
)
SELECT s.master_customer_id,
       COALESCE(m.loyalty_tier, 'Not in CRM')  AS loyalty_tier,
       m.region,
       m.city,
       s.first_order_date,
       s.last_order_date,
       s.recency_days,
       s.orders,
       ROUND(s.net_sales, 2)                   AS net_sales,
       ROUND(s.net_sales / s.orders, 2)        AS avg_order_value,
       CASE WHEN s.r >= 4 AND s.f >= 4 AND s.m >= 4 THEN 'Champions'
            WHEN s.r >= 3 AND s.f >= 4               THEN 'Loyal'
            WHEN s.r >= 4 AND s.f <= 2               THEN 'New / promising'
            WHEN s.r <= 2 AND s.f >= 4               THEN 'At risk (high value)'
            WHEN s.r <= 2 AND s.f <= 2               THEN 'Lost'
            WHEN s.r <= 2                            THEN 'Hibernating'
            ELSE 'Need attention' END          AS rfm_segment
FROM scored s
LEFT JOIN dim_customer m ON m.customer_id = s.master_customer_id;

-- vw_kpi_headline: one row - the 6 KPI cards (must equal Q1, Q4 and Q14).
CREATE OR REPLACE VIEW vw_kpi_headline AS
SELECT
  ROUND(SUM(IF(f.order_status NOT IN ('Cancelled', 'RTO'), f.net_amount, 0)) / 1e5, 2)                AS net_sales_lakh,
  COUNT(DISTINCT IF(f.order_status NOT IN ('Cancelled', 'RTO'), f.order_id, NULL))                    AS orders,
  ROUND(SUM(IF(f.order_status NOT IN ('Cancelled', 'RTO'), f.net_amount, 0))
        / COUNT(DISTINCT IF(f.order_status NOT IN ('Cancelled', 'RTO'), f.order_id, NULL)), 0)        AS aov_inr,
  ROUND(100 * SUM(IF(f.order_status NOT IN ('Cancelled', 'RTO'), f.net_amount - f.cost_amount, 0))
        / SUM(IF(f.order_status NOT IN ('Cancelled', 'RTO') AND f.cost_amount IS NOT NULL, f.net_amount, 0)), 1) AS gross_margin_pct,
  ROUND(100 * SUM(f.channel IN ('Website', 'App') AND f.order_status = 'Returned')
        / SUM(f.channel IN ('Website', 'App') AND f.order_status IN ('Delivered', 'Returned')), 1)    AS return_rate_pct,
  (SELECT ROUND(SUM(refund_amount) / 1e5, 2) FROM fact_return)                                       AS refunds_lakh,
  (SELECT ROUND(100 * SUM(net_after_refunds_inr) / SUM(target_inr), 1) FROM vw_region_month_target)  AS target_achievement_pct
FROM fact_order_line f;
