# 03 · Data Cleaning Log

Log **every** issue the moment you find it. Give it an ID (`DQ-01`, `DQ-02`, …) and reference that ID in your SQL / Power Query comments.

| ID | Source / file | Column | Issue (with a real example) | Rows affected | Rule / decision | Tool | Verified by |
|---|---|---|---|---|---|---|---|
| DQ-01 | orders/north, orders/south | order_id | Footer rows at the end of every file: `--- End of export: 928 rows ---` (North), `*** End of Report ***` (South) | 24 (12 + 12) | Delete rows whose `order_id` starts with `---` or `***` | MySQL | day1_profiling.sql §DQ-01..05 |
| DQ-02 | orders/south, east, west | all | Header row repeated mid-file (`Order No,Line,Order Dt…` in SEP25, JAN26, FEB26) | 6 (S 3, W 2, E 1) | Delete rows where `order_id` = header text | MySQL | §DQ-01..05 |
| DQ-03 | orders/all, returns | all | Completely blank rows (also cause the `Row 437/910/1364 doesn't contain data` load warnings in returns) | 31 orders + 3 returns | Delete rows with blank key | MySQL | §DQ-01..05, §DQ-40 |
| DQ-04 | customers .xlsx, products .xlsx, targets .xlsx | — | Title rows above the header (header on row 4), merged title cell in catalogue, 4 blank rows in CRM export, `Total` row in targets | 3 files (4 blank + 1 Total row) | Keep header + data only when exporting to `outputs/staging_csv/` | Python (`xlsx_to_staging_csv.py`) | Staged counts 6,368 / 252 / 4 |
| DQ-05 | orders/all, stores_master | order_id, customer_id, store_code | QA test orders `TEST-0001`, customer `TEST001`, store `QA-TEST`, price ₹1.00; plus `QA-TEST` row in store master | 17 order rows + 1 store | Exclude test orders and QA store | MySQL | §DQ-01..05 |
| DQ-06 | orders/all | all | Exact duplicate rows inside the same file (re-run exports) | 244 extra rows | Keep one copy (`ROW_NUMBER()` per line) | MySQL | §DQ-06 |
| DQ-07 | orders/all | order_id, line_no | Same order line appears in two monthly files (status update, e.g. Shipped → Delivered) | 2,681 lines | **Latest `file_month` wins**; grain = order_id + line_no → 24,175 lines, 15,036 orders | MySQL | §DQ-07 |
| DQ-08 | orders/all | order_id | Leading spaces / lower case: ` KNN250400069`, `knn250400089` | 423 | `UPPER(TRIM())` | MySQL | §DQ-08 |
| DQ-09 | orders/south | all | Different header names and order (`Order No`, `Rate (Rs)`, `Disc %`…), UTF-8 BOM | 12 files / 8,405 rows | Column mapping in `01_load_raw_data.sql` | MySQL load | Load check: South 8,405 |
| DQ-10 | orders/east | all | Semicolon delimiter, LF line endings | 12 files / 4,215 rows | `FIELDS TERMINATED BY ';' LINES TERMINATED BY '\n'` | MySQL load | Load check: East 4,215 |
| DQ-11 | orders/all | order_date, delivery_date | Mixed date formats per region: `01/04/2025`, `01-04-2025`, `2025-04-01` | North 328 dd-mm + 229 ISO · South 807 dd/mm · West 387 ISO | Parse with a date function that tries each pattern | MySQL (stored function) | §DQ-11..15 |
| DQ-12 | orders/north | order_date | Excel serial numbers: `45767` | 140 | `DATE('1899-12-30') + INTERVAL n DAY` | MySQL | §DQ-11..15 |
| DQ-13 | orders/north | order_date | Two-digit year: `05/04/25` | 116 | `%d/%m/%y` → 2025 | MySQL | §DQ-11..15 |
| DQ-14 | orders/east | order_date | Text month: `02-Apr-25` | 605 | `STR_TO_DATE(x,'%d-%b-%y')` | MySQL | §DQ-11..15 |
| DQ-15 | orders/west | order_date | Pune store `W-PUN-02` wrote **US dates (mm/dd/yyyy)** in the Aug-25 → Jan-26 files: `09/14/2025` | 173 rows (112 provably US, middle part > 12) | For W-PUN-02 + file_month 2025-08…2026-01 parse as `%m/%d/%Y` | MySQL | §DQ-15 |
| DQ-16 | orders/all | unit_price | Numbers stored as text: `3,349.00` (South), `Rs. 1699`, `₹999` | 6,173 (South 4,498) | Strip `₹`, `Rs.`, `,` → DECIMAL(10,2) | MySQL | §DQ-16 |
| DQ-17 | orders/all | discount | Discount in 3 scales: `20%`, `0.2`, `20`; plus blanks | % 6,391 · fraction 4,157 · blank 1,808 · out of range 9 | Remove `%`; if < 1 ×100; blank → 0; flag > 100 / negative | MySQL | §DQ-17 |
| DQ-18 | orders/all | quantity | Text / zero / negative / decimal: `1 pcs`, `0`, `-1`, `2.0`, blank, `120` | 596 (pcs 218, neg 100, blank 122, zero 95, decimal 57, 120 ×4) | Strip text, `ABS()`, decimals → INT; 0/blank → flag; 120 → flag as outlier | MySQL | §DQ-18 |
| DQ-19 | orders/all | channel | 12 spellings for 3 channels: `Website`, `web`, `WEB`, `Web Site`, `APP`, `Mobile App`, `POS`, `In-Store`, `store` | 8,177 non-canonical | CASE map → Website / App / Store | MySQL | §DQ-19..21 |
| DQ-20 | orders/all | payment_mode | 26 spellings for 8 modes: `COD`, `C.O.D`, `Cash on Delivery`, `cod`, `CC`, `DC`, `Card EMI`, `E-Wallet`, `cash ` | 5,703 non-canonical | CASE map → 8 values | MySQL | §DQ-19..21 |
| DQ-21 | orders/all | order_status | 17 spellings: `delivered`, `Canceled`, `Return`, `Returned to Origin`, `rto`, `In Transit`, `Processing` | 4,875 non-canonical | Map → Delivered / Shipped / Pending / Cancelled / Returned / RTO | MySQL | §DQ-19..21 |
| DQ-22 | orders/all, stores_master | store_code | Lower case / trailing space: `n-onl-00`, `N-ONL-00 `; store master `W-PUN-02 ` | 505 order rows + 1 store | `UPPER(TRIM())` | MySQL | §DQ-22..24 |
| DQ-23 | orders/all | sku | SKU without hyphens `KNGR0029`, trailing space `KN-HK-0012 `, lower case | 2,146 (674 no hyphen) | Upper, trim, re-insert hyphens `KN-XX-0000` | MySQL | §DQ-22..24 |
| DQ-24 | orders/all | customer_id | 4 formats: `C03292`, `CUST-02928`, `C2747` (no zero-padding), `c04797` | 3,637 (prefix 1,310, short 1,309, case/space 1,018) | Extract digits → `C` + LPAD(5); blank (838) = guest → NULL | MySQL | §DQ-22..24 |
| DQ-25 | orders/all | ship_pincode | `NA`, spaces `122 045`, 5-digit `16004` | 775 | Remove spaces; not 6 digits → NULL | MySQL | §DQ-25 |
| DQ-26 | orders/all | shipping_fee | `Free`, `₹49`, blanks (order-level fee) | Free 2,438 · ₹ 233 · blank 10,793 | `Free`/blank → 0; strip ₹; count once per order | MySQL | §DQ-26 |
| DQ-27 | stores_master | region, city, opened_on | Region `N`, `S`, `south`, `east`; city aliases `N. Delhi`, `Calcutta`, `BBSR`, `Amdavad`; mixed date formats | 17 rows | Map region/city; parse dates; drop QA-TEST → 16 stores | MySQL | §DQ-27 |
| DQ-28 | customers master | customer_id | Same ID twice with conflicting data: `C00077` city `Gauhati` vs `Guwahati`, email `na` | 38 extra rows (2 exact) | Keep one row per ID (most complete) | MySQL | §DQ-28 |
| DQ-29 | customers master + delta | email, mobile | **Same person registered twice** under 2 IDs | 120 emails, 123 mobiles on 2+ IDs | Keep all IDs (7,150) but add `person_id` → 7,020 real people | MySQL | §DQ-28..35 |
| DQ-30 | customers delta | all | Delta (Jan–Mar 2026) holds 820 new + 60 changed customers | 60 overrides | **Delta wins** over master | MySQL | §DQ-28..35 |
| DQ-31 | customers master | gender | 15 spellings: `M`, `male`, `MALE`, `f`, `U`, `O`, `Prefer not to say`, blank | 6,368 | Map → M / F / Other / Unknown | MySQL | §DQ-28..35 |
| DQ-32 | customers master | loyalty_tier | `PLATINUM`, `Plat.`, `gold `, `-`, blank, `Bronze` (not a valid tier) | 14 spellings, 1,592 blank/`-` | Map → Platinum / Gold / Silver / None | MySQL | §DQ-28..35 |
| DQ-33 | customers master | marketing_opt_in | 10 spellings: `Yes`, `Y`, `y`, `TRUE`, `1`, `No`, `N`, `FALSE`, `0`, blank | 6,368 | Map → 1 / 0 | MySQL | §DQ-28..35 |
| DQ-34 | customers master | city, state | City aliases `Bombay`, `Madras`, `Calcutta`, `BLR`, `Hyd`, `Gurgaon`; state codes `MH`, `KA`, case variants | 1,890+ alias rows | Alias map → canonical city / full state | MySQL | §DQ-28..35 |
| DQ-35 | customers master | mobile, email | Mobile `+91 92914 27711`, `06387588134`; email `na`, trailing spaces | mobile 2,502 non-standard · email 232 | Keep last 10 digits; `na` → NULL; trim | MySQL | §DQ-28..35 |
| DQ-36 | customers master | signup_date, date_of_birth | Mixed `23-01-2019` vs `2019-01-23`; 191 blank DOB | 3,804 dd-mm-yyyy | Same date function as DQ-11 | MySQL | §DQ-28..35 |
| DQ-37 | products | sku | Price-revision rows: `KN-BS-0005` MRP 549 (2024-10-29) and 499 (2025-12-28) | 252 rows → 240 SKUs | Keep latest `Last Updated` per SKU | MySQL | §DQ-36..39 |
| DQ-38 | products | category, sub_category | 29 category spellings (`Electronics `, `Home and Kitchen`, `GROCERY`, `Baby & Toys`) → 8; sub-category 52 → 40 | 252 | Trim + map | MySQL | §DQ-36..39 |
| DQ-39 | products | mrp, cost_price | MRP as text `₹ 20,449.00`; cost > MRP (`KN-SF-0013` MRP 3,507.48 cost 5,399 – looks swapped); missing cost | 76 text · 2 cost > MRP · 3 missing | Strip symbols; flag cost > MRP; missing cost → NULL (exclude from margin) | MySQL | §DQ-36..39 |
| DQ-40 | returns | all | Exact duplicate rows | 27 | Keep one | MySQL | §DQ-40 |
| DQ-41 | returns | order_ref | Prefix `ORD#KNN250400034` | 140 | Remove `ORD#` | MySQL | §DQ-40 |
| DQ-42 | returns | order_ref | Orphan returns – order not in any export: `KNN250493333` | 13 | Exclude, log → 1,383 returns | MySQL | §DQ-40 |
| DQ-43 | returns | return_reason | 28 free-text variants: `too big`, `SIZE ISSUE`, `box damaged`, `changed my mind` | 1,423 | Map → 6 standard reasons | MySQL | §DQ-40 |
| DQ-44 | returns | item_condition, refund_amt, return_date | Case variants `RESALEABLE`; refund `₹1,249.00`; dates ISO / dd-mm / text month | 208 text-month dates | Map / strip / parse | MySQL | §DQ-40 |
| DQ-45 | orders vs returns | order_status | Returns log is the truth: order system not always updated to `Returned` | to measure Day 2 | Returned = exists in clean returns | MySQL | Day 2 |
| DQ-46 | reference/targets | all | Wide layout (one column per month), values in **₹ lakh**, `Total` row | 4 regions × 12 months | Unpivot with `UNION ALL`, ×100,000 → ₹ | MySQL | Day 2 |
| DQ-47 | customers master | date_of_birth | Placeholder birth date `01-01-1900` (impossible age 125) | 66 | Treat as unknown → NULL | MySQL | Profiling_Day1 sheet |
| DQ-48 | customers master | email | Email without `@`: `arun.reddy949.gmail.com` | 36 | Invalid → NULL (keep the customer) | MySQL | Profiling_Day1 sheet |
| DQ-49 | products | status | 6 spellings: `Active`, `active`, `ACTIVE`, `Discontinued`, `discontinued`, `DISC` | 32 | Map → Active / Discontinued | MySQL | Profiling_Day1 sheet |
| DQ-50 | orders/all | ship_pincode | Dummy pincode `000000` | 17 | → NULL (part of DQ-25 rule) | MySQL | Profiling_Day1 sheet |
| DQ-51 | orders vs customers | customer_id | Orphan customers: ID in orders but in neither CRM master nor delta (after normalising `CUST-`/short/case) | 121 rows / 112 IDs | Keep sales; map to `Unknown customer` member so totals are not lost | MySQL | Day 2 orphan check |
| DQ-52 | orders/all | delivery_date | Delivered before ordered (impossible) | 9 (ISO-dated rows only; full count after date parsing) | Flag `dq_flag`, exclude from delivery-time analysis | MySQL | Day 2 |
| DQ-53 | returns vs orders | return_date | Return received before the order date | 1 (ISO rows; full count Day 2) | Flag, keep refund | MySQL | Day 2 |
| DQ-54 | customers master + delta | customer_name | Names in ALL CAPS `SWATI MUKHERJEE` or all lower case `kunal bhatt` (found in review after Day 2 build) | 581 caps + 501 lower = 1,082 | `fn_title_case_if_flat()` → `Swati Mukherjee`; mixed-case names (`D'Souza`) left as typed | MySQL | 0 all-caps / 0 all-lower after rebuild |

### Decision principles (agree these as a team on Day 1)
1. **Never delete silently** – if a row is removed, the rule and the count are logged here.
2. **Prefer flagging to deleting** for suspicious-but-possible values (e.g. very large quantities): add a `dq_flag` column.
3. **Fix at the earliest layer** – types and spellings in staging, business rules in the clean tables.
4. **One rule, one place** – the same rule must not be implemented differently in Excel and SQL.

### Summary (filled on Day 2 – output of `sql/03_validation_checks.sql`)
| Table | Raw rows | Rows removed | Clean rows | Control total met? |
|---|---|---|---|---|
| fact_order_line | 27,178 staged | 78 junk (24 footers, 6 headers, 31 blanks, 17 test) + 2,925 older/duplicate versions (DQ-06, DQ-07) | 24,175 lines · 15,036 orders | ✅ 24,175 · 15,036 |
| dim_customer | 6,368 master + 880 delta | 38 repeated master IDs + 60 master rows replaced by delta | 7,150 IDs → 7,020 people | ✅ 7,150 · 7,020 |
| dim_product | 252 | 12 older price rows (kept in `product_price_history`) | 240 | ✅ 240 |
| dim_store | 17 | 1 (QA-TEST) | 16 | ✅ 16 |
| fact_return | 1,426 | 3 blank + 27 duplicates + 13 orphans | 1,383 | ✅ 1,383 |
| fact_target | 4 × 12 wide | – | 48 | ✅ 48 |
| Net sales excl. Cancelled & RTO | | | ₹468.75 L | ✅ −0.16 % vs 469.48 (±1 %) |
| Refunds | | | ₹30.36 L | ✅ +0.70 % vs 30.15 (±1 %) |

All other checks: 0 NULL keys/prices, 0 non-positive quantities, 0 bad discounts, clean code lists (3 channels, 8 payment modes,
6 statuses, 4 regions), 0 orphan SKUs/stores/returns, 0 dates outside FY, region = order_id letter on every line.

### Day 2 decisions (judgement calls – agreed and documented)
| Decision | Why | Effect |
|---|---|---|
| Category taken from the SKU code (`KN-EL-` → Electronics), not the free-text column | A code cannot be misspelt; 29 spellings → 8 | 240 SKUs, 8 categories |
| Cost > MRP (`KN-SF-0013`, `KN-BS-0027`) = columns swapped → swap back | Cost 5,399 vs MRP 3,507.48; MRPs end in 9 | 2 SKUs flagged |
| 3 SKUs without cost → cost NULL | Never invent a cost | excluded from margin, flagged |
| Quantity 0 / blank → 1; negative → ABS | A line with a price is a sale of at least one unit | 182 + 85 lines flagged |
| Discount `110%` → 10 % | Out of range, most likely a typing error | 8 lines flagged |
| Blank unit price → MRP valid on the order date (price history) | 26,882 of 26,918 priced lines = catalogue MRP | 155 lines flagged |
| Shipping fee only on line 1 | Fee is order-level; South repeats it on every line | no double counting |
| Pune `W-PUN-02` + files Aug-25…Jan-26 → `%m/%d/%Y` | Kick-off notes; proof: with the rule all 284 Pune dates fall in their file month window, without it `08/15/2025` is invalid | 166 lines |
| Order status → `Returned` when the line is in the returns log (DQ-45) | Returns log is the source of truth | 133 Delivered lines → Returned, flagged |
| Loyalty tier `Bronze` → `None` | Legacy tier, not in the current programme | flagged on customer |
| Duplicate registrations: same email OR mobile → `master_customer_id` = earliest signup ID | CRM rule from Fatima | 130 IDs linked |
| Orphan customers (105 lines) kept, flagged | They are real sales | revenue not lost |

**Reconciliation notes.** Net sales −0.16 % and refunds +0.70 % (₹30.36 L) are inside the ±1 % tolerance. 1,203 refunds equal the
line value exactly; **20 returns were refunded more than the line value (≈ ₹45k in total)** – a finding for Supply Chain.
All money text is converted by one helper, `fn_to_amount()` (section A), so the rule lives in one place.
