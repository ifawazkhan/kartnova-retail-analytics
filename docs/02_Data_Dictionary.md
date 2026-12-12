# 02 · Data Dictionary

> **Observed** columns are for you to fill in on Day 1 (what you actually see in the raw data).
> The **clean type** column tells you what the cleaned field must become in MySQL.

## A. Orders – `raw_data/orders/<region>/` (48 files, one row = one order line)

North, West and East use the standard header below. **South** uses different names and a different column order (mapping in the last column).

| Standard column | Meaning | Clean type | Observed issues (fill in) | South header |
|---|---|---|---|---|
| order_id | Order number, e.g. `KNS250400057` (KN + region letter + yymm + sequence) | VARCHAR(15) | Footers `--- End of export ---`/`*** End of Report ***`, repeated headers, blanks, `TEST-0001`, spaces/lower case ` KNN…`, `knn…` (DQ-01..08) | Order No |
| line_no | Line within the order (1–4) | TINYINT | Same order_id+line_no in 2 monthly files (2,681 lines) → latest file wins (DQ-07) | Line |
| order_date | Date the order was placed | DATE | 6 formats: `01/04/2025`, `01-04-2025`, `2025-04-01`, `45767`, `05/04/25`, `02-Apr-25`; Pune US dates Aug-25→Jan-26 (DQ-11..15) | Order Dt |
| customer_id | CRM ID `C00001`…; blank = guest checkout | VARCHAR(6) NULL | `C03292`, `CUST-02928`, `C2747`, `c04797`; 838 blank = guest; `TEST001` (DQ-05, DQ-24) | Cust ID |
| store_code | Store or online fulfilment centre, e.g. `S-BLR-01`, `S-ONL-00` | VARCHAR(10) | Lower case / trailing space `n-onl-00`, `N-ONL-00 `; `QA-TEST` (DQ-05, DQ-22) | Store |
| channel | Website / App / Store | VARCHAR(10) | 12 spellings: `web`, `WEB`, `Web Site`, `APP`, `Mobile App`, `POS`, `In-Store` (DQ-19) | Sales Channel |
| sku | Product code `KN-XX-0000` | VARCHAR(10) | No hyphens `KNGR0029`, trailing space, lower case (DQ-23) | Item Code |
| product_name | Name as typed in the order system (use the catalogue name) | — | Free text; use catalogue name | Item Desc |
| quantity | Units | INT | `1 pcs`, `0`, `-1`, `2.0`, blank, outlier `120` (DQ-18) | Qty |
| unit_price | Price per unit before discount (₹, incl. GST) | DECIMAL(10,2) | `3,349.00` (South), `Rs. 1699`, `₹999` (DQ-16) | Rate (Rs) |
| discount | Line discount percentage | DECIMAL(5,2) (0–100) | `20%` / `0.2` / `20`, blanks, 9 out of range (DQ-17) | Disc % |
| shipping_fee | **Order-level** delivery charge (₹) | DECIMAL(8,2) | `Free`, `₹49`, blanks (DQ-26) | Ship Charges |
| payment_mode | UPI, Credit Card, Debit Card, COD, Net Banking, Wallet, EMI, Cash | VARCHAR(15) | 26 spellings: `C.O.D`, `Cash on Delivery`, `cod`, `CC`, `DC`, `E-Wallet` (DQ-20) | Payment |
| order_status | Delivered, Shipped, Pending, Cancelled, Returned, RTO | VARCHAR(10) | 17 spellings: `delivered`, `Canceled`, `Return`, `Returned to Origin`, `In Transit`, `Processing` (DQ-21) | Status |
| delivery_date | Date delivered (blank if not delivered) | DATE NULL | Same mixed formats as order_date; blank when not delivered (DQ-11) | Delivered On |
| ship_pincode | 6-digit delivery PIN code (blank for store sales) | CHAR(6) NULL | `NA`, `122 045`, 5-digit `16004`, `000000`; blank for store sales (DQ-25, DQ-50) | PIN |

## B. Customers – `raw_data/customers/`

**Master** (`crm_customer_master_2026-01-02.xlsx`, sheet `CRM_Export`, header on row 4) and **delta** (`delta/crm_delta_2026Q1.csv`).

| Master column | Delta column | Meaning | Clean type |
|---|---|---|---|
| Customer ID | cust_id | `C00001`… | VARCHAR(6) PK |
| Customer Name | name | Full name | VARCHAR(80) |
| Gender | gender | M / F / Other / Unknown | VARCHAR(10) |
| Date of Birth | dob | | DATE NULL |
| Email | email | | VARCHAR(100) NULL |
| Mobile | phone | 10-digit Indian mobile | CHAR(10) NULL |
| City | city | Canonical city name | VARCHAR(40) |
| State | state | Full state name | VARCHAR(40) |
| Signup Date | signup_dt | | DATE |
| Loyalty Tier | tier | Platinum / Gold / Silver / None | VARCHAR(10) |
| Marketing Opt-In | opt_in | Yes / No | TINYINT(1) |
| — | last_modified | When the delta record was created | DATE |

## C. Products – `raw_data/products/product_catalogue_FY2025-26.xlsx` (sheet `Catalogue`, header on row 4)

| Column | Meaning | Clean type |
|---|---|---|
| SKU | `KN-<category code>-0000` | VARCHAR(10) PK |
| Product Name | | VARCHAR(80) |
| Category / Sub-Category | 8 categories, 40 sub-categories | VARCHAR(30) |
| Brand | | VARCHAR(30) NULL |
| MRP | Maximum retail price (₹) | DECIMAL(10,2) |
| Cost Price | Landed cost to KartNova (₹) | DECIMAL(10,2) |
| Launch Date | First sellable date | DATE |
| Status | Active / Discontinued | VARCHAR(12) |
| Last Updated | Date of this catalogue row | DATE |

## D. Returns – `raw_data/returns/returns_log_FY2025-26.txt` (pipe-delimited)

| Column | Meaning | Clean type |
|---|---|---|
| return_id | `RT000001`… | VARCHAR(8) PK |
| order_ref | Order number (match to `order_id`) | VARCHAR(15) |
| sku | Returned product | VARCHAR(10) |
| return_date | Date received at warehouse | DATE |
| return_reason | Free text → map to 6 standard reasons | VARCHAR(30) |
| refund_amt | Refund paid (₹) | DECIMAL(10,2) |
| item_condition | Resaleable / Opened / Damaged | VARCHAR(12) |
| processed_by | Warehouse code (WH-DEL, WH-BLR, WH-KOL, WH-MUM) | VARCHAR(6) |

Standard return reasons: *Damaged in transit, Wrong item delivered, Size/fit issue, Quality not as expected, Changed mind, Late delivery.*

## E. Reference – `raw_data/reference/`

**stores_master.csv**: store_code, store_name, city, state, region, store_type (Flagship / Express / Online FC), opened_on.

**regional_sales_targets_FY2025-26.xlsx** (sheet `Targets`, header on row 4): one row per region, **one column per month (Apr-25 … Mar-26)**,
values in **₹ lakh**. Must be unpivoted to `region, month_start, target_inr`.

## F. Things to look for (non-exhaustive)
Title/footer rows · repeated headers · blank rows · exact and cross-file duplicates · mixed date formats · numbers stored as text with
symbols · inconsistent spellings and case · leading/trailing spaces · invalid or impossible values · orphan keys · test records ·
unit mismatches. **There are more than 25 distinct issue types. Find them, log them, fix them.**
