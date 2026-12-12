/* ============================================================================
   KartNova Retail Analytics  |  02_cleaning_TODO.sql
   ----------------------------------------------------------------------------
   Builds the CLEAN star schema from the staging tables.

     Section A  helper function fn_parse_date ............ GIVEN (study it)
     Section B  clean tables (target schema) ............. GIVEN
     Section C  map_city_alias + dim_store ............... WORKED EXAMPLE
     Section D  dim_date ................................. WORKED EXAMPLE
     Section E  dim_product .............................. TODO
     Section F  dim_customer ............................. TODO
     Section G  fact_order_line .......................... TODO (biggest task)
     Section H  fact_return .............................. TODO
     Section I  fact_target (unpivot) .................... TODO

   Rules: reference a cleaning-log ID in a comment for every rule (-- DQ-07 ...),
   never touch raw_data/, and re-run this whole script top-to-bottom to rebuild.
   Tip: the default collation is case-INsensitive, so SELECT DISTINCT hides
   'CHENNAI' vs 'Chennai'. To see every raw variant use:
        SELECT DISTINCT city COLLATE utf8mb4_bin FROM stg_customers_master;
   ========================================================================== */

USE kartnova;

/* ---------------------------------------------------------------------------
   A. HELPER: fn_parse_date(text, us_format)
   Recognises every date layout found in the raw files and returns a DATE.
   p_us_format = TRUE  -> treat nn/nn/nnnn as MM/DD/YYYY (you decide when!)
   If CREATE FUNCTION fails with error 1418, run once as admin:
        SET GLOBAL log_bin_trust_function_creators = 1;
   --------------------------------------------------------------------------- */
DROP FUNCTION IF EXISTS fn_parse_date;
DELIMITER $$
CREATE FUNCTION fn_parse_date(p_txt VARCHAR(30), p_us_format BOOLEAN)
RETURNS DATE
DETERMINISTIC NO SQL
BEGIN
  DECLARE t VARCHAR(30) DEFAULT TRIM(p_txt);
  IF t IS NULL OR t = '' THEN RETURN NULL; END IF;
  IF t REGEXP '^[0-9]{5}$' THEN                                   -- Excel serial number, e.g. 45762
    RETURN DATE_ADD('1899-12-30', INTERVAL CAST(t AS UNSIGNED) DAY);
  END IF;
  IF t REGEXP '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN RETURN STR_TO_DATE(t, '%Y-%m-%d'); END IF;   -- 2025-10-31
  IF t REGEXP '^[0-9]{2}-[A-Za-z]{3}-[0-9]{4}$' THEN RETURN STR_TO_DATE(t, '%d-%b-%Y'); END IF; -- 31-Oct-2025
  IF t REGEXP '^[0-9]{2}-[A-Za-z]{3}-[0-9]{2}$' THEN RETURN STR_TO_DATE(t, '%d-%b-%y'); END IF; -- 31-Oct-25
  IF t REGEXP '^[0-9]{2}/[0-9]{2}/[0-9]{2}$' THEN RETURN STR_TO_DATE(t, '%d/%m/%y'); END IF;     -- 31/10/25  (watch the century!)
  IF t REGEXP '^[0-9]{2}-[0-9]{2}-[0-9]{4}$' THEN RETURN STR_TO_DATE(t, '%d-%m-%Y'); END IF;     -- 31-10-2025
  IF t REGEXP '^[0-9]{2}/[0-9]{2}/[0-9]{4}$' THEN                                               -- 31/10/2025 or 10/31/2025
    RETURN IF(p_us_format, STR_TO_DATE(t, '%m/%d/%Y'), STR_TO_DATE(t, '%d/%m/%Y'));
  END IF;
  RETURN NULL;                                                     -- unknown layout: investigate!
END$$
DELIMITER ;

-- Quick self-test (expect 2025-10-31 on every row):
SELECT fn_parse_date('45961', FALSE) AS serial, fn_parse_date('2025-10-31', FALSE) AS iso,
       fn_parse_date('31-Oct-25', FALSE) AS dmon, fn_parse_date('31-10-2025', FALSE) AS dmy_dash,
       fn_parse_date('31/10/2025', FALSE) AS dmy, fn_parse_date('10/31/2025', TRUE) AS us;

-- DQ-16/39/44 helper: money text -> DECIMAL. '₹ 1,299.50', 'Rs. 1299', '3,349.00' -> 1299.50 / 1299 / 3349.
-- 'Rs.' is removed FIRST (else 'Rs. 1299' -> '.1299'). The CONVERT(... USING utf8mb4) is required:
-- on this MySQL build CAST(REGEXP_REPLACE(...) AS DECIMAL) silently drops the decimals ('989.10' -> 989.00).
DROP FUNCTION IF EXISTS fn_to_amount;
DELIMITER $$
CREATE FUNCTION fn_to_amount(p_txt VARCHAR(30))
RETURNS DECIMAL(12,2)
DETERMINISTIC NO SQL
BEGIN
  DECLARE t VARCHAR(30) DEFAULT CONVERT(REGEXP_REPLACE(COALESCE(p_txt, ''), 'Rs\\.|[^0-9.]', '') USING utf8mb4);
  IF t = '' THEN RETURN NULL; END IF;
  RETURN CAST(t AS DECIMAL(12,2));
END$$
DELIMITER ;

SELECT fn_to_amount('₹ 1,299.50') AS rupee, fn_to_amount('Rs. 1299') AS rs, fn_to_amount('989.10') AS plain,
       fn_to_amount('Free') AS free_is_null;                         -- 1299.50 / 1299.00 / 989.10 / NULL

-- DQ-54 helper: 'SWATI MUKHERJEE' / 'swati mukherjee' -> 'Swati Mukherjee' (MySQL has no INITCAP).
-- Only touches text that is entirely upper or lower case, so 'D'Souza' or 'McKenzie' stay as typed.
DROP FUNCTION IF EXISTS fn_title_case;
DROP FUNCTION IF EXISTS fn_title_case_if_flat;
DELIMITER $$
CREATE FUNCTION fn_title_case_if_flat(p_txt VARCHAR(120))
RETURNS VARCHAR(120)
DETERMINISTIC NO SQL
BEGIN
  DECLARE result VARCHAR(120) DEFAULT '';
  DECLARE i INT DEFAULT 1;
  DECLARE ch VARCHAR(1);                        -- VARCHAR, not CHAR: CHAR(1) turns ' ' into ''
  DECLARE prev VARCHAR(1) DEFAULT ' ';
  IF p_txt IS NULL THEN RETURN NULL; END IF;
  IF BINARY p_txt <> BINARY UPPER(p_txt) AND BINARY p_txt <> BINARY LOWER(p_txt) THEN RETURN p_txt; END IF;
  WHILE i <= CHAR_LENGTH(p_txt) DO
    SET ch = SUBSTRING(p_txt, i, 1);
    SET result = CONCAT(result, IF(prev IN (' ', '-', '''', '.'), UPPER(ch), LOWER(ch)));
    SET prev = ch;
    SET i = i + 1;
  END WHILE;
  RETURN result;
END$$
DELIMITER ;

SELECT fn_title_case_if_flat('SWATI MUKHERJEE') AS caps, fn_title_case_if_flat('anil d''souza') AS lower_case,
       fn_title_case_if_flat('Ravi McKenzie') AS mixed;              -- Swati Mukherjee / Anil D'Souza / Ravi McKenzie

/* ---------------------------------------------------------------------------
   B. CLEAN TABLES (target schema). No foreign keys yet: you will FIND orphans
      first (03_validation_checks.sql) and decide what to do with them.
   --------------------------------------------------------------------------- */
DROP TABLE IF EXISTS fact_target, fact_return, fact_order_line, dim_customer, dim_product, dim_store, dim_date, map_city_alias;

CREATE TABLE map_city_alias (
  alias   VARCHAR(40) PRIMARY KEY,     -- any spelling seen in the raw data (compared case-insensitively)
  city    VARCHAR(40) NOT NULL,        -- canonical city name
  region  VARCHAR(10) NOT NULL         -- sales region of that city
);

CREATE TABLE dim_store (
  store_code  VARCHAR(10) PRIMARY KEY,
  store_name  VARCHAR(60) NOT NULL,
  city        VARCHAR(40) NOT NULL,
  state       VARCHAR(40) NOT NULL,
  region      VARCHAR(10) NOT NULL,
  store_type  VARCHAR(12) NOT NULL,
  opened_on   DATE
);

CREATE TABLE dim_date (
  date_key        DATE PRIMARY KEY,
  year            SMALLINT NOT NULL,
  month           TINYINT NOT NULL,
  month_name      CHAR(3) NOT NULL,
  month_start     DATE NOT NULL,
  fiscal_year     CHAR(7) NOT NULL,
  fiscal_quarter  CHAR(2) NOT NULL,
  fiscal_month    TINYINT NOT NULL,       -- April = 1 ... March = 12
  week_day        CHAR(3) NOT NULL,
  is_weekend      TINYINT(1) NOT NULL
);

CREATE TABLE dim_product (
  sku           VARCHAR(10) PRIMARY KEY,
  product_name  VARCHAR(80) NOT NULL,
  category      VARCHAR(30) NOT NULL,
  sub_category  VARCHAR(30) NOT NULL,
  brand         VARCHAR(30),
  mrp           DECIMAL(10,2),
  cost_price    DECIMAL(10,2),
  launch_date   DATE,
  status        VARCHAR(12),
  last_updated  DATE,
  dq_flag       VARCHAR(100)
);

CREATE TABLE dim_customer (
  customer_id         VARCHAR(6) PRIMARY KEY,
  full_name           VARCHAR(80),
  gender              VARCHAR(10),
  dob                 DATE,
  email               VARCHAR(100),
  mobile              CHAR(10),
  city                VARCHAR(40),
  state               VARCHAR(40),
  region              VARCHAR(10),
  signup_date         DATE,
  loyalty_tier        VARCHAR(10),
  marketing_opt_in    TINYINT(1),
  master_customer_id  VARCHAR(6),      -- same as customer_id, or the surviving ID for a duplicate registration
  source              VARCHAR(6),      -- 'master' or 'delta'
  dq_flag             VARCHAR(100)
);

CREATE TABLE fact_order_line (
  order_id       VARCHAR(15) NOT NULL,
  line_no        TINYINT NOT NULL,
  order_date     DATE NOT NULL,
  customer_id    VARCHAR(6) NULL,        -- NULL = guest checkout
  store_code     VARCHAR(10) NOT NULL,
  region         VARCHAR(10) NOT NULL,
  channel        VARCHAR(10) NOT NULL,
  sku            VARCHAR(10) NOT NULL,
  quantity       INT NOT NULL,
  unit_price     DECIMAL(10,2) NOT NULL,
  discount_pct   DECIMAL(5,2) NOT NULL,
  gross_amount   DECIMAL(12,2) NOT NULL, -- quantity * unit_price
  net_amount     DECIMAL(12,2) NOT NULL, -- gross_amount * (1 - discount_pct/100)
  cost_amount    DECIMAL(12,2),          -- quantity * cost_price
  shipping_fee   DECIMAL(8,2) NOT NULL DEFAULT 0,  -- order-level: only on line 1
  payment_mode   VARCHAR(15) NOT NULL,
  order_status   VARCHAR(10) NOT NULL,
  delivery_date  DATE NULL,
  ship_pincode   CHAR(6) NULL,
  source_file    VARCHAR(60),
  dq_flag        VARCHAR(200),
  PRIMARY KEY (order_id, line_no)
);

CREATE TABLE fact_return (
  return_id       VARCHAR(8) PRIMARY KEY,
  order_id        VARCHAR(15) NOT NULL,
  sku             VARCHAR(10) NOT NULL,
  return_date     DATE,
  return_reason   VARCHAR(30) NOT NULL,   -- one of the 6 standard reasons
  refund_amount   DECIMAL(10,2),
  item_condition  VARCHAR(12),
  warehouse       VARCHAR(6),
  dq_flag         VARCHAR(100)
);

CREATE TABLE fact_target (
  region       VARCHAR(10) NOT NULL,
  month_start  DATE NOT NULL,
  target_lakh  DECIMAL(10,2) NOT NULL,
  target_inr   DECIMAL(14,2) NOT NULL,
  PRIMARY KEY (region, month_start)
);

/* ---------------------------------------------------------------------------
   C. WORKED EXAMPLE: city alias map + dim_store
   Pattern to copy: TRIM / UPPER for codes, a mapping table for spellings,
   CASE for small code lists, fn_parse_date for dates, WHERE to drop test rows.
   --------------------------------------------------------------------------- */
INSERT INTO map_city_alias (alias, city, region) VALUES
  -- canonical names map to themselves (matching is case-insensitive, so 'CHENNAI' also hits 'Chennai')
  ('New Delhi','New Delhi','North'), ('Gurugram','Gurugram','North'), ('Noida','Noida','North'),
  ('Chandigarh','Chandigarh','North'), ('Jaipur','Jaipur','North'), ('Lucknow','Lucknow','North'),
  ('Bengaluru','Bengaluru','South'), ('Chennai','Chennai','South'), ('Hyderabad','Hyderabad','South'),
  ('Kochi','Kochi','South'), ('Coimbatore','Coimbatore','South'), ('Mysuru','Mysuru','South'),
  ('Kolkata','Kolkata','East'), ('Bhubaneswar','Bhubaneswar','East'), ('Patna','Patna','East'),
  ('Guwahati','Guwahati','East'), ('Ranchi','Ranchi','East'),
  ('Mumbai','Mumbai','West'), ('Pune','Pune','West'), ('Ahmedabad','Ahmedabad','West'),
  ('Surat','Surat','West'), ('Nagpur','Nagpur','West'), ('Indore','Indore','West'),
  -- aliases found in stores_master.csv
  ('N. Delhi','New Delhi','North'), ('Bangalore','Bengaluru','South'), ('Calcutta','Kolkata','East'),
  ('BBSR','Bhubaneswar','East'), ('Amdavad','Ahmedabad','West');
  -- DQ-34: customer-file aliases are added in section F.

INSERT INTO dim_store (store_code, store_name, city, state, region, store_type, opened_on)
SELECT
  UPPER(TRIM(s.store_code))                       AS store_code,   -- DQ-22: 'W-PUN-02 ' has a trailing space
  TRIM(s.store_name)                              AS store_name,
  COALESCE(m.city, TRIM(s.city))                  AS city,         -- DQ-27: city aliases / upper case
  TRIM(s.state)                                   AS state,
  CASE UPPER(LEFT(TRIM(s.region), 1))                              -- DQ-27: 'N', 'south', 'North'
       WHEN 'N' THEN 'North' WHEN 'S' THEN 'South'
       WHEN 'E' THEN 'East'  WHEN 'W' THEN 'West' END AS region,
  TRIM(s.store_type)                              AS store_type,
  fn_parse_date(s.opened_on, FALSE)               AS opened_on     -- DQ-27: mixed ISO and dd/mm/yyyy
FROM stg_stores AS s
LEFT JOIN map_city_alias AS m
       ON m.alias = TRIM(s.city)
WHERE UPPER(TRIM(s.store_code)) <> 'QA-TEST';                      -- DQ-05: QA test store

SELECT * FROM dim_store ORDER BY region, store_code;               -- expect 16 rows, no NULLs

/* ---------------------------------------------------------------------------
   D. WORKED EXAMPLE: dim_date with a recursive CTE (Indian fiscal year)
   --------------------------------------------------------------------------- */
INSERT INTO dim_date
WITH RECURSIVE d AS (
  SELECT DATE('2025-04-01') AS dt
  UNION ALL
  SELECT dt + INTERVAL 1 DAY FROM d WHERE dt < '2026-03-31'
)
SELECT
  dt,
  YEAR(dt),
  MONTH(dt),
  DATE_FORMAT(dt, '%b'),
  DATE_FORMAT(dt, '%Y-%m-01'),
  'FY25-26',
  CONCAT('Q', FLOOR(MOD(MONTH(dt) + 8, 12) / 3) + 1),     -- Apr-Jun = Q1 ... Jan-Mar = Q4
  MOD(MONTH(dt) + 8, 12) + 1,                             -- April = 1
  DATE_FORMAT(dt, '%a'),
  DAYOFWEEK(dt) IN (1, 7)
FROM d;

SELECT fiscal_quarter, MIN(date_key), MAX(date_key), COUNT(*) FROM dim_date GROUP BY fiscal_quarter;  -- 4 rows, 365 days

/* ---------------------------------------------------------------------------
   E. dim_product  (expected: 240 rows)
   --------------------------------------------------------------------------- */
-- Price history keeps EVERY catalogue row (DQ-37) so blank order prices can be filled
-- with the MRP that was valid on the order date (DQ-16).
DROP TABLE IF EXISTS product_price_history;
CREATE TABLE product_price_history AS
SELECT REGEXP_REPLACE(UPPER(TRIM(sku)), '^KN-?([A-Z]{2})-?([0-9]{4})$', 'KN-$1-$2') AS sku,   -- DQ-23: case, spaces, hyphens
       fn_to_amount(mrp)                                                         AS mrp,          -- DQ-39: '₹ 20,449.00'
       fn_parse_date(last_updated, FALSE)                                         AS valid_from
FROM stg_products;

INSERT INTO dim_product
WITH src AS (
  SELECT
    REGEXP_REPLACE(UPPER(TRIM(sku)), '^KN-?([A-Z]{2})-?([0-9]{4})$', 'KN-$1-$2')   AS sku,
    TRIM(REGEXP_REPLACE(product_name, ' +', ' '))                                    AS product_name,
    TRIM(sub_category)                                                                AS sub_raw,
    NULLIF(TRIM(brand), '')                                                           AS brand,
    fn_to_amount(mrp)                                                                 AS mrp,
    fn_to_amount(cost_price)                                                          AS cost_price,
    fn_parse_date(launch_date, FALSE)                                                 AS launch_date,
    CASE WHEN UPPER(TRIM(status)) LIKE 'DISC%' THEN 'Discontinued' ELSE 'Active' END  AS status,        -- DQ-49
    fn_parse_date(last_updated, FALSE)                                                AS last_updated,
    stg_id
  FROM stg_products
),
ranked AS (
  -- DQ-37: price-revision rows -> keep the latest 'Last Updated' per SKU
  SELECT src.*, ROW_NUMBER() OVER (PARTITION BY sku ORDER BY last_updated DESC, stg_id DESC) AS rn
  FROM src
),
sub_canon AS (
  -- DQ-38: sub-category differs only by case -> the capitalised spelling wins ('A' sorts before 'a' in binary)
  SELECT LOWER(sub_raw) AS sub_key, MIN(sub_raw COLLATE utf8mb4_bin) AS sub_category
  FROM src GROUP BY LOWER(sub_raw)
)
SELECT
  r.sku,
  r.product_name,
  CASE SUBSTRING(r.sku, 4, 2)          -- DQ-38: 29 category spellings -> derive from the SKU code (cannot be misspelt)
       WHEN 'EL' THEN 'Electronics'          WHEN 'HK' THEN 'Home & Kitchen'
       WHEN 'FA' THEN 'Fashion'              WHEN 'BP' THEN 'Beauty & Personal Care'
       WHEN 'GR' THEN 'Grocery & Gourmet'    WHEN 'SF' THEN 'Sports & Fitness'
       WHEN 'BS' THEN 'Books & Stationery'   WHEN 'TB' THEN 'Toys & Baby' END,
  s.sub_category,
  r.brand,
  GREATEST(r.mrp, COALESCE(r.cost_price, 0)),                                   -- DQ-39: cost > MRP = swapped columns
  IF(r.cost_price > r.mrp, r.mrp, r.cost_price),
  r.launch_date,
  r.status,
  r.last_updated,
  NULLIF(CONCAT_WS('; ',
      IF(r.cost_price > r.mrp, 'cost>MRP: values swapped', NULL),
      IF(r.cost_price IS NULL, 'missing cost: excluded from margin', NULL)), '')
FROM ranked r
JOIN sub_canon s ON s.sub_key = LOWER(r.sub_raw)
WHERE r.rn = 1;

SELECT COUNT(*) AS dim_product_rows, COUNT(DISTINCT category) AS categories, COUNT(DISTINCT sub_category) AS sub_categories,
       SUM(dq_flag IS NOT NULL) AS flagged FROM dim_product;                    -- expect 240 / 8 / 40 / 5


/* ---------------------------------------------------------------------------
   F. dim_customer  (expected: 7,150 customer IDs, 7,020 real people)
   --------------------------------------------------------------------------- */
-- DQ-34: extra city aliases found in the customer files (old names, abbreviations, upper case)
INSERT INTO map_city_alias (alias, city, region) VALUES
  ('Delhi','New Delhi','North'), ('Gurgaon','Gurugram','North'), ('Lko','Lucknow','North'),
  ('BLR','Bengaluru','South'), ('Madras','Chennai','South'), ('Hyd','Hyderabad','South'),
  ('Cochin','Kochi','South'), ('Kovai','Coimbatore','South'), ('Mysore','Mysuru','South'),
  ('Gauhati','Guwahati','East'), ('Bombay','Mumbai','West'), ('Poona','Pune','West');

-- DQ-34: state codes and spellings -> full state name (matching is case-insensitive)
DROP TABLE IF EXISTS map_state;
CREATE TABLE map_state (alias VARCHAR(40) PRIMARY KEY, state VARCHAR(40) NOT NULL);
INSERT INTO map_state VALUES
  ('AS','Assam'), ('BR','Bihar'), ('CH','Chandigarh'), ('DL','Delhi'), ('GJ','Gujarat'), ('HR','Haryana'),
  ('JH','Jharkhand'), ('KA','Karnataka'), ('KL','Kerala'), ('MP','Madhya Pradesh'), ('MH','Maharashtra'),
  ('OD','Odisha'), ('RJ','Rajasthan'), ('TN','Tamil Nadu'), ('TS','Telangana'), ('UP','Uttar Pradesh'),
  ('WB','West Bengal'),
  ('Assam','Assam'), ('Bihar','Bihar'), ('Chandigarh','Chandigarh'), ('Delhi','Delhi'), ('Gujarat','Gujarat'),
  ('Haryana','Haryana'), ('Jharkhand','Jharkhand'), ('Karnataka','Karnataka'), ('Kerala','Kerala'),
  ('Madhya Pradesh','Madhya Pradesh'), ('Maharashtra','Maharashtra'), ('Odisha','Odisha'),
  ('Rajasthan','Rajasthan'), ('Tamil Nadu','Tamil Nadu'), ('Telangana','Telangana'),
  ('Uttar Pradesh','Uttar Pradesh'), ('West Bengal','West Bengal');

INSERT INTO dim_customer
WITH unioned AS (
  SELECT 'master' AS source, stg_id, customer_id AS id_raw, customer_name AS name_raw, gender, date_of_birth AS dob_raw,
         email, mobile, city, state, signup_date AS signup_raw, loyalty_tier AS tier_raw, marketing_opt_in AS opt_raw,
         DATE('2026-01-02') AS as_of
  FROM stg_customers_master
  UNION ALL
  SELECT 'delta', stg_id, cust_id, name, gender, dob, email, phone, city, state, signup_dt, tier, opt_in,
         fn_parse_date(last_modified, FALSE)
  FROM stg_customers_delta
),
cleaned AS (
  SELECT
    u.source, u.stg_id, u.as_of,
    CONCAT('C', LPAD(REGEXP_REPLACE(u.id_raw, '[^0-9]', ''), 5, '0'))                      AS customer_id,   -- DQ-24: 'c01234'
    -- name: collapse spaces, drop 'Mr. '/'Ms. ', turn 'Sharma, Rahul' into 'Rahul Sharma'
    -- DQ-54: ALL CAPS / all lower names -> Title Case (mixed-case names such as 'D'Souza' are left as typed)
    fn_title_case_if_flat(
      REGEXP_REPLACE(
        REGEXP_REPLACE(TRIM(REGEXP_REPLACE(u.name_raw, ' +', ' ')), '^(Mr|Mrs|Ms|Dr)\\.? ', ''),
        '^([^,]+), *(.+)$', '$2 $1'))                                                       AS full_name,
    CASE UPPER(LEFT(TRIM(u.gender), 1))                                                     -- DQ-31
         WHEN 'M' THEN 'Male' WHEN 'F' THEN 'Female' WHEN 'O' THEN 'Other' ELSE 'Unknown' END AS gender,
    fn_parse_date(u.dob_raw, FALSE)                                                         AS dob_parsed,
    IF(LOWER(TRIM(u.email)) REGEXP '^[^@ ]+@[^@ ]+\\.[a-z.]+$', LOWER(TRIM(u.email)), NULL) AS email,        -- DQ-35, DQ-48
    NULLIF(TRIM(u.email), '') IS NOT NULL AND LOWER(TRIM(u.email)) <> 'na'
      AND LOWER(TRIM(u.email)) NOT REGEXP '^[^@ ]+@[^@ ]+\\.[a-z.]+$'                     AS bad_email,
    IF(RIGHT(REGEXP_REPLACE(u.mobile, '[^0-9]', ''), 10) REGEXP '^[6-9][0-9]{9}$',
       RIGHT(REGEXP_REPLACE(u.mobile, '[^0-9]', ''), 10), NULL)                             AS mobile,       -- DQ-35
    COALESCE(c.city, TRIM(u.city))                                                          AS city,         -- DQ-34
    COALESCE(s.state, TRIM(u.state))                                                        AS state,
    c.region,
    fn_parse_date(u.signup_raw, FALSE)                                                      AS signup_date,  -- DQ-36
    CASE WHEN UPPER(TRIM(u.tier_raw)) LIKE 'PLAT%' THEN 'Platinum'                          -- DQ-32
         WHEN UPPER(TRIM(u.tier_raw)) = 'GOLD'     THEN 'Gold'
         WHEN UPPER(TRIM(u.tier_raw)) = 'SILVER'   THEN 'Silver'
         ELSE 'None' END                                                                    AS loyalty_tier,
    UPPER(TRIM(u.tier_raw)) = 'BRONZE'                                                      AS legacy_bronze,
    IF(UPPER(TRIM(u.opt_raw)) IN ('Y','YES','TRUE','1'), 1, 0)                              AS marketing_opt_in, -- DQ-33
    -- completeness score: used to pick the best copy when the master exports an ID twice (DQ-28)
    (TRIM(u.email) NOT IN ('', 'na')) + (TRIM(u.mobile) <> '') + (TRIM(u.dob_raw) <> '')
      + (TRIM(u.tier_raw) NOT IN ('', '-')) + (TRIM(u.gender) <> '')                       AS completeness
  FROM unioned u
  LEFT JOIN map_city_alias c ON c.alias = TRIM(u.city)
  LEFT JOIN map_state      s ON s.alias = TRIM(u.state)
  WHERE TRIM(u.id_raw) <> ''                                                                -- DQ-03: blank rows
),
ranked AS (
  -- DQ-30: delta (newer) beats master; DQ-28: duplicate master rows -> most complete copy
  SELECT cleaned.*,
         ROW_NUMBER() OVER (PARTITION BY customer_id
                            ORDER BY (source = 'delta') DESC, as_of DESC, completeness DESC, stg_id DESC) AS rn
  FROM cleaned
)
SELECT
  customer_id, full_name, gender,
  CASE WHEN dob_parsed = '1900-01-01' THEN NULL                                            -- DQ-47: placeholder
       WHEN dob_parsed > '2026-03-31' THEN dob_parsed - INTERVAL 100 YEAR                   -- '06/07/62' -> 2062 -> 1962
       ELSE dob_parsed END,
  email, mobile, city, state, region, signup_date, loyalty_tier, marketing_opt_in,
  customer_id,                                                                              -- master_customer_id: set below
  source,
  NULLIF(CONCAT_WS('; ',
     IF(dob_parsed = '1900-01-01', 'dob placeholder 1900', NULL),
     IF(bad_email, 'invalid email', NULL),
     IF(legacy_bronze, 'legacy tier Bronze -> None', NULL)), '')
FROM ranked
WHERE rn = 1;

-- DQ-29: the same person registered twice (same email OR same mobile under different IDs).
-- Label propagation: every customer starts with its own rank (earliest signup = rank 1); each pass copies
-- the smallest rank across shared emails and mobiles. 4 passes are enough for chains like A-email-B-mobile-C.
DROP TABLE IF EXISTS wrk_person;
CREATE TABLE wrk_person AS
SELECT customer_id, email, mobile,
       ROW_NUMBER() OVER (ORDER BY signup_date, customer_id) AS seq,
       ROW_NUMBER() OVER (ORDER BY signup_date, customer_id) AS label
FROM dim_customer;
ALTER TABLE wrk_person ADD PRIMARY KEY (customer_id), ADD INDEX (email), ADD INDEX (mobile);

DROP PROCEDURE IF EXISTS sp_link_duplicates;
DELIMITER $$
CREATE PROCEDURE sp_link_duplicates()
BEGIN
  DECLARE i INT DEFAULT 0;
  WHILE i < 4 DO
    DROP TABLE IF EXISTS wrk_min;
    CREATE TABLE wrk_min AS
      SELECT p.customer_id,
             LEAST(p.label,
                   COALESCE((SELECT MIN(q.label) FROM wrk_person q WHERE q.email  = p.email),  p.label),
                   COALESCE((SELECT MIN(q.label) FROM wrk_person q WHERE q.mobile = p.mobile), p.label)) AS new_label
      FROM wrk_person p;
    UPDATE wrk_person p JOIN wrk_min m USING (customer_id) SET p.label = m.new_label;
    SET i = i + 1;
  END WHILE;
  DROP TABLE IF EXISTS wrk_min;
END$$
DELIMITER ;
CALL sp_link_duplicates();
DROP PROCEDURE sp_link_duplicates;

UPDATE dim_customer d
JOIN wrk_person p  ON p.customer_id = d.customer_id
JOIN wrk_person sv ON sv.seq = p.label                                     -- surviving ID = earliest signup in the group
SET d.master_customer_id = sv.customer_id,
    d.dq_flag = IF(sv.customer_id <> d.customer_id,
                   NULLIF(CONCAT_WS('; ', d.dq_flag, CONCAT('duplicate registration of ', sv.customer_id)), ''),
                   d.dq_flag);
DROP TABLE wrk_person;

SELECT COUNT(*) AS customer_ids, COUNT(DISTINCT master_customer_id) AS real_people,
       SUM(source = 'delta') AS from_delta, SUM(region IS NULL) AS no_region FROM dim_customer;   -- expect 7,150 / 7,020


/* ---------------------------------------------------------------------------
   G. fact_order_line  (expected: 24,175 rows, 15,036 distinct orders)
   Work table wrk_order_line keeps every real staged row with its cleaned values,
   so each step can be counted and audited.
   --------------------------------------------------------------------------- */
DROP TABLE IF EXISTS wrk_order_line;
CREATE TABLE wrk_order_line AS
SELECT
  s.stg_id, s.region, s.file_month, s.source_file,
  -- G2 keys ------------------------------------------------------------------
  UPPER(TRIM(s.order_id))                                                            AS order_id,      -- DQ-08
  CAST(TRIM(s.line_no) AS UNSIGNED)                                                  AS line_no,
  CASE WHEN TRIM(s.customer_id) = '' OR s.customer_id IS NULL THEN NULL               -- guest checkout
       ELSE CONCAT('C', LPAD(REGEXP_REPLACE(s.customer_id, '[^0-9]', ''), 5, '0')) END AS customer_id, -- DQ-24
  UPPER(TRIM(s.store_code))                                                          AS store_code,    -- DQ-22
  REGEXP_REPLACE(UPPER(TRIM(s.sku)), '^KN-?([A-Z]{2})-?([0-9]{4})$', 'KN-$1-$2')     AS sku,           -- DQ-23
  -- G3 dates -----------------------------------------------------------------
  -- DQ-15: Pune billing terminal wrote MM/DD/YYYY in the Aug-2025 .. Jan-2026 exports
  (UPPER(TRIM(s.store_code)) = 'W-PUN-02' AND s.file_month BETWEEN '2025-08' AND '2026-01') AS us_date,
  fn_parse_date(s.order_date,
      UPPER(TRIM(s.store_code)) = 'W-PUN-02' AND s.file_month BETWEEN '2025-08' AND '2026-01') AS order_date,    -- DQ-11..15
  fn_parse_date(s.delivery_date,
      UPPER(TRIM(s.store_code)) = 'W-PUN-02' AND s.file_month BETWEEN '2025-08' AND '2026-01') AS delivery_date,
  -- raw values kept for G5/G6 -------------------------------------------------
  s.quantity AS qty_raw, s.unit_price AS price_raw, s.discount AS disc_raw, s.shipping_fee AS ship_raw,
  s.channel AS channel_raw, s.payment_mode AS pay_raw, s.order_status AS status_raw, s.ship_pincode AS pin_raw,
  -- G4: latest file wins (DQ-07); exact re-run duplicates (DQ-06) fall out too
  ROW_NUMBER() OVER (PARTITION BY UPPER(TRIM(s.order_id)), CAST(TRIM(s.line_no) AS UNSIGNED)
                     ORDER BY s.file_month DESC, s.stg_id DESC) AS rn
FROM stg_orders s
WHERE s.order_id REGEXP '^ *[Kk][Nn]'                                   -- G1: DQ-01 footers, DQ-02 headers, DQ-03 blanks
  AND UPPER(TRIM(s.customer_id)) <> 'TEST001'                          -- DQ-05: QA test orders
  AND UPPER(TRIM(s.store_code))  <> 'QA-TEST'
  AND UPPER(s.order_id) NOT LIKE '%TOTAL%';

SELECT 'G1 real rows' AS step, COUNT(*) AS n_rows FROM wrk_order_line                 -- 27,100
UNION ALL SELECT 'G4 after de-duplication', COUNT(*) FROM wrk_order_line WHERE rn = 1 -- 24,175
UNION ALL SELECT 'G3 unparsed order dates', COUNT(*) FROM wrk_order_line WHERE order_date IS NULL;  -- 0

INSERT INTO fact_order_line
WITH g5 AS (
  SELECT w.*,
    -- DQ-18: '2 pcs', '-1', '2.0' -> whole positive number; 0 / blank -> 1 (flagged)
    ABS(ROUND(CAST(REGEXP_SUBSTR(w.qty_raw, '-?[0-9]+(\\.[0-9]+)?') AS DECIMAL(10,2))))        AS qty_num,
    -- DQ-16: '₹1,299', 'Rs. 1299', '1,299.00' -> fn_to_amount (section A)
    fn_to_amount(w.price_raw)                                                                    AS price_num,
    -- DQ-17: '10%', '0.1', '10' all mean ten percent; blank = no discount
    CAST(COALESCE(NULLIF(REPLACE(TRIM(w.disc_raw), '%', ''), ''), '0') AS DECIMAL(8,4))        AS disc_num,
    -- DQ-26: 'Free' / blank -> 0, '₹49' -> 49
    COALESCE(fn_to_amount(w.ship_raw), 0)                                                       AS ship_num
  FROM wrk_order_line w
  WHERE w.rn = 1
),
g6 AS (
  SELECT g5.*,
    IF(qty_num IS NULL OR qty_num = 0, 1, qty_num)                                              AS quantity,
    COALESCE(price_num,
             (SELECT h.mrp FROM product_price_history h                                         -- blank price -> MRP valid that day
              WHERE h.sku = g5.sku
              ORDER BY (h.valid_from <= g5.order_date) DESC,
                       IF(h.valid_from <= g5.order_date, h.valid_from, NULL) DESC, h.valid_from
              LIMIT 1))                                                                         AS unit_price,
    CASE WHEN disc_num > 100 THEN disc_num - 100                                                -- DQ-17: '110%' = typo for 10%
         WHEN disc_num > 0 AND disc_num < 1 THEN disc_num * 100
         ELSE disc_num END                                                                      AS discount_pct,
    CASE UPPER(TRIM(channel_raw))                                                               -- DQ-19
         WHEN 'WEBSITE' THEN 'Website' WHEN 'WEB' THEN 'Website' WHEN 'WEB SITE' THEN 'Website'
         WHEN 'APP' THEN 'App' WHEN 'MOBILE APP' THEN 'App'
         WHEN 'STORE' THEN 'Store' WHEN 'IN-STORE' THEN 'Store' WHEN 'POS' THEN 'Store' END     AS channel,
    CASE UPPER(TRIM(pay_raw))                                                                   -- DQ-20
         WHEN 'UPI' THEN 'UPI'
         WHEN 'CREDIT CARD' THEN 'Credit Card' WHEN 'CC' THEN 'Credit Card'
         WHEN 'DEBIT CARD' THEN 'Debit Card'   WHEN 'DC' THEN 'Debit Card'
         WHEN 'COD' THEN 'COD' WHEN 'C.O.D' THEN 'COD' WHEN 'CASH ON DELIVERY' THEN 'COD'
         WHEN 'NET BANKING' THEN 'Net Banking' WHEN 'NETBANKING' THEN 'Net Banking'
         WHEN 'WALLET' THEN 'Wallet' WHEN 'E-WALLET' THEN 'Wallet'
         WHEN 'EMI' THEN 'EMI' WHEN 'CARD EMI' THEN 'EMI' WHEN 'NO COST EMI' THEN 'EMI'
         WHEN 'CASH' THEN 'Cash' END                                                            AS payment_mode,
    CASE UPPER(TRIM(status_raw))                                                                -- DQ-21
         WHEN 'DELIVERED' THEN 'Delivered'
         WHEN 'SHIPPED' THEN 'Shipped' WHEN 'IN TRANSIT' THEN 'Shipped'
         WHEN 'PENDING' THEN 'Pending' WHEN 'PROCESSING' THEN 'Pending'
         WHEN 'CANCELLED' THEN 'Cancelled' WHEN 'CANCELED' THEN 'Cancelled'
         WHEN 'RETURNED' THEN 'Returned' WHEN 'RETURN' THEN 'Returned'
         WHEN 'RTO' THEN 'RTO' WHEN 'RETURNED TO ORIGIN' THEN 'RTO' END                          AS order_status,
    IF(REPLACE(pin_raw, ' ', '') REGEXP '^[1-9][0-9]{5}$', REPLACE(pin_raw, ' ', ''), NULL)     AS ship_pincode  -- DQ-25, DQ-50
  FROM g5
)
SELECT
  g.order_id, g.line_no, g.order_date, g.customer_id, g.store_code, g.region, g.channel, g.sku,
  g.quantity, g.unit_price, g.discount_pct,
  ROUND(g.quantity * g.unit_price, 2)                                                     AS gross_amount,  -- G7
  ROUND(g.quantity * g.unit_price * (1 - g.discount_pct / 100), 2)                        AS net_amount,
  ROUND(g.quantity * p.cost_price, 2)                                                     AS cost_amount,   -- NULL if no cost
  IF(g.line_no = 1, g.ship_num, 0)                                                        AS shipping_fee,  -- order-level (South repeats it)
  g.payment_mode, g.order_status, g.delivery_date, g.ship_pincode, g.source_file,
  NULLIF(CONCAT_WS('; ',                                                                  -- G8: flag, never delete
     IF(g.qty_num IS NULL OR g.qty_num = 0, 'qty 0/blank -> 1', NULL),
     IF(CAST(REGEXP_SUBSTR(g.qty_raw, '-?[0-9]+') AS SIGNED) < 0, 'negative qty -> abs', NULL),
     IF(g.quantity >= 50, 'bulk quantity', NULL),
     IF(g.price_num IS NULL, 'price filled from catalogue', NULL),
     IF(g.disc_num > 100, 'discount >100% -> -100', NULL),
     IF(g.us_date AND g.order_date IS NOT NULL, 'Pune US date format', NULL),
     IF(g.delivery_date < g.order_date, 'delivered before ordered', NULL),                -- DQ-52
     IF(g.order_status = 'Cancelled' AND g.delivery_date IS NOT NULL, 'cancelled but has delivery date', NULL),
     IF(g.customer_id IS NOT NULL AND c.customer_id IS NULL, 'orphan customer', NULL)     -- DQ-51
  ), '')
FROM g6 g
LEFT JOIN dim_product  p ON p.sku = g.sku
LEFT JOIN dim_customer c ON c.customer_id = g.customer_id;

SELECT COUNT(*) AS order_lines, COUNT(DISTINCT order_id) AS orders,
       ROUND(SUM(IF(order_status NOT IN ('Cancelled','RTO'), net_amount, 0)) / 1e5, 2) AS net_sales_lakh
FROM fact_order_line;                                                    -- 24,175 / 15,036 / ~469.48


/* ---------------------------------------------------------------------------
   H. fact_return  (expected: 1,383 rows)
   --------------------------------------------------------------------------- */
INSERT INTO fact_return
WITH r AS (
  SELECT
    UPPER(TRIM(return_id))                                                                   AS return_id,
    UPPER(TRIM(REPLACE(REPLACE(order_ref, 'ORD#', ''), 'ord#', '')))                         AS order_id,    -- DQ-41
    REGEXP_REPLACE(UPPER(TRIM(sku)), '^KN-?([A-Z]{2})-?([0-9]{4})$', 'KN-$1-$2')             AS sku,         -- DQ-23
    fn_parse_date(return_date, FALSE)                                                        AS return_date, -- DQ-44
    CASE                                                                                     -- DQ-43: 28 texts -> 6 reasons
      WHEN LOWER(return_reason) REGEXP 'damag'                                  THEN 'Damaged in transit'
      WHEN LOWER(return_reason) REGEXP 'wrong|different item'                   THEN 'Wrong item delivered'
      WHEN LOWER(return_reason) REGEXP 'size|fit|too big|too small'             THEN 'Size/fit issue'
      WHEN LOWER(return_reason) REGEXP 'quality|defective|not as described'     THEN 'Quality not as expected'
      WHEN LOWER(return_reason) REGEXP 'late|delay'                             THEN 'Late delivery'
      WHEN LOWER(return_reason) REGEXP 'mind|mistake|no longer'                 THEN 'Changed mind'
    END                                                                                      AS return_reason,
    fn_to_amount(refund_amt)                                                                 AS refund_amount, -- DQ-44
    CONCAT(UPPER(LEFT(TRIM(item_condition), 1)), LOWER(SUBSTRING(TRIM(item_condition), 2))) AS item_condition,
    UPPER(TRIM(processed_by))                                                                AS warehouse,
    -- DQ-40: exact duplicate rows share every column -> keep the first
    ROW_NUMBER() OVER (PARTITION BY return_id, order_ref, sku, return_date, return_reason, refund_amt,
                                    item_condition, processed_by ORDER BY stg_id)            AS dup_rn
  FROM stg_returns
  WHERE TRIM(return_id) <> ''                                                                -- DQ-03: blank rows
),
matched AS (
  -- DQ-42: keep only returns whose order line exists. Same SKU can sit on 2 lines of one order -> pick one.
  SELECT r.*, f.order_date, f.net_amount,
         ROW_NUMBER() OVER (PARTITION BY r.return_id ORDER BY f.line_no) AS line_rn
  FROM r
  JOIN fact_order_line f ON f.order_id = r.order_id AND f.sku = r.sku
  WHERE r.dup_rn = 1
)
SELECT return_id, order_id, sku, return_date, return_reason, refund_amount, item_condition, warehouse,
       NULLIF(CONCAT_WS('; ',
         IF(return_date < order_date, 'return before order date', NULL),                    -- DQ-53
         IF(refund_amount > net_amount, 'refund > net line value', NULL)), '')
FROM matched
WHERE line_rn = 1;

SELECT (SELECT COUNT(*) FROM stg_returns WHERE TRIM(return_id) <> '')  AS real_rows,      -- 1,423
       (SELECT COUNT(*) FROM fact_return)                               AS kept,           -- 1,383
       ROUND((SELECT SUM(refund_amount) FROM fact_return) / 1e5, 2)     AS refunds_lakh;   -- ~30.15

-- DQ-45: the returns log is the truth. Order lines with a logged return become 'Returned'.
UPDATE fact_order_line f
JOIN (SELECT DISTINCT order_id, sku FROM fact_return) r ON r.order_id = f.order_id AND r.sku = f.sku
SET f.dq_flag = NULLIF(CONCAT_WS('; ', f.dq_flag, CONCAT('status ', f.order_status, ' -> Returned (returns log)')), ''),
    f.order_status = 'Returned'
WHERE f.order_status IN ('Delivered', 'Shipped', 'Pending');


/* ---------------------------------------------------------------------------
   I. fact_target  (expected: 48 rows = 4 regions x 12 months)  DQ-46: wide, in Rs lakh
   --------------------------------------------------------------------------- */
INSERT INTO fact_target (region, month_start, target_lakh, target_inr)
SELECT region, month_start, target_lakh, target_lakh * 100000
FROM (
            SELECT TRIM(region) AS region, DATE('2025-04-01') AS month_start, CAST(apr_25 AS DECIMAL(10,2)) AS target_lakh FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-05-01'), CAST(may_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-06-01'), CAST(jun_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-07-01'), CAST(jul_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-08-01'), CAST(aug_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-09-01'), CAST(sep_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-10-01'), CAST(oct_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-11-01'), CAST(nov_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2025-12-01'), CAST(dec_25 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2026-01-01'), CAST(jan_26 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2026-02-01'), CAST(feb_26 AS DECIMAL(10,2)) FROM stg_targets_wide
  UNION ALL SELECT TRIM(region), DATE('2026-03-01'), CAST(mar_26 AS DECIMAL(10,2)) FROM stg_targets_wide
) t
WHERE region <> 'Total';

SELECT region, COUNT(*) AS months, SUM(target_lakh) AS fy_target_lakh FROM fact_target GROUP BY region;  -- 4 x 12

SELECT 'Clean star schema built. Next: 03_validation_checks.sql' AS next_step;
