# Copilot instructions – KartNova Retail Analytics project

This repository is a data-analytics capstone. Use this context for every suggestion and chat answer.

## Project context
- Fictional Indian omnichannel retailer **KartNova Retail**; analysis period **FY 2025-26 = 1 Apr 2025 – 31 Mar 2026** (Indian fiscal year, Q1 = Apr–Jun).
- Currency is INR. Report large values in **₹ lakh** (1 lakh = 1,00,000) or **₹ crore** (1 crore = 1,00,00,000).
- Regions: North, South, East, West. Channels: Website, App, Store.

## Data rules
- Files in `raw_data/` are **read-only**. Never suggest editing them; transform in SQL, Power Query or Python instead.
- Staging tables (`stg_*`) hold raw text exactly as loaded. Clean tables are `dim_*` and `fact_*`.
- Net sales = quantity × unit_price × (1 − discount_pct/100). Exclude cancelled and RTO lines. Shipping is an order-level charge and is **not** part of net sales.
- When orders are duplicated across monthly files, keep the row from the **latest file_month**.
- Every cleaning step must reference an issue ID from `docs/03_Data_Cleaning_Log.md` in a comment, e.g. `-- DQ-07: normalise payment modes`.

## SQL conventions
- Target **MySQL 8.4**. Prefer CTEs and window functions; do not use features MySQL lacks (no `FULL OUTER JOIN`, no `QUALIFY`, no `ILIKE`).
- `snake_case` names, upper-case SQL keywords, one clause per line, money as `DECIMAL(12,2)`, dates as `DATE`.
- Parse text dates with `STR_TO_DATE` and explicit format strings; never rely on implicit conversion.
- Scripts live in `sql/` and are numbered in run order.

## Excel conventions
- Excel 365: prefer `XLOOKUP`, `SUMIFS`, `LET`, `FILTER`, structured table references, and Power Query for repeatable cleaning.

## Python (optional stretch)
- pandas + matplotlib only. Read every file with `dtype=str` first, then convert explicitly.

## Answer style
- Explain *why* a query works in 2–3 lines, and suggest one check that proves the result is right (row count, control total, sample rows).
