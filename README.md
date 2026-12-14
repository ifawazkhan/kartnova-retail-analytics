# KartNova Retail – FY 2025-26 Sales & Operations Analytics

> **One version of the truth for FY 2025-26:** 54 messy raw files from 5 systems → a reconciled MySQL star schema → 20 answered business
> questions → an interactive Excel dashboard and a board report with 5 ₹-quantified recommendations.
>
> MySQL 8/9 · Excel (Power Query, formulas, charts) · Python (pandas, openpyxl, matplotlib) · GitHub Copilot · Git/GitHub
>
> *KartNova Retail Pvt. Ltd. is a **fictional** company; every customer, order and amount is synthetic training data.*

## The business problem
Ananya Rao (Head of Sales & Growth) needed a data-backed review of **FY 2025-26 (1 Apr 2025 – 31 Mar 2026)** for the FY 2026-27 strategy offsite,
because every team quoted different numbers. Six questions: real net sales vs target by month and region · which categories make money and where
discounts eat margin · who the best customers are and whether loyalty works · where and why returns and failed deliveries happen (is the East a
logistics problem?) · is cash-on-delivery worth it · 3–5 recommendations with numbers.
Brief: [`docs/00_stakeholder_inputs/`](docs/00_stakeholder_inputs) · [`docs/01_Project_Brief.md`](docs/01_Project_Brief.md)

## Dashboard
![KartNova FY 2025-26 dashboard](outputs/charts/dashboard.png)

[`excel/KartNova_Dashboard.xlsx`](excel/KartNova_Dashboard.xlsx) – 6 KPI cards, 5 charts whose titles update with the 4 filters (Region, Month, Channel, Category), key-insights strip.
Power BI version: [`docs/07_PowerBI_Guide.md`](docs/07_PowerBI_Guide.md).

## Key insights
| | Insight | Evidence |
|---|---|---|
| 1 | **₹438.4 L net sales after refunds = 99.1 % of target.** North missed all 12 months (90.3 %, ₹12 L short – the whole miss); East beat every month (108.1 %). | Q4 |
| 2 | **Fashion is 22 % of sales but 46 % of gross profit; Electronics is 40 % of sales at a 4.1 % margin.** Margin turns negative above 20 % discount (Electronics/Grocery above 10 %); ₹5.8 L sold below cost. | Q7–Q9 |
| 3 | **The East has a logistics problem:** 3.6× the transit damage (3.4 vs 0.9 per 100 deliveries) and 2 extra delivery days (6.1 vs 4.1), with the same product mix. | Q15, Q17 |
| 4 | **COD loses 20.1 % of its value** (10.9 % refused at the door) vs 4.3 % for prepaid – ≈ ₹10 L extra lost. | Q16 |
| 5 | **885 Champions = 46 % of customer sales; 379 high-value customers (₹54 L) have gone quiet for ~6 months.** Loyalty drives frequency (7.5 vs 1.9 orders), not basket size. | Q10–Q12, Q20 |

**Recommendations (₹30–38 L a year):** fix the East last mile · category discount caps · COD fee + OTP confirmation · Fashion fit finder · win-back and second-order programme.
Full report: [`outputs/report/KartNova_FY2025-26_Analysis_Report.md`](outputs/report/KartNova_FY2025-26_Analysis_Report.md) ·
slides: [`outputs/report/KartNova_FY2025-26_Presentation.pptx`](outputs/report/KartNova_FY2025-26_Presentation.pptx) ·
practice script: [`outputs/report/Presentation_Script.md`](outputs/report/Presentation_Script.md)

## Pipeline
```
raw_data/ (54 files, read-only)
  → python/xlsx_to_staging_csv.py ........ 3 .xlsx → outputs/staging_csv/
  → sql/00, 01 ........................... MySQL staging tables stg_* (raw text, 27,178 order rows)
  → sql/02_cleaning_TODO.sql ............. star schema: dim_date, dim_store, dim_product, dim_customer,
                                           fact_order_line, fact_return, fact_target (every rule tagged DQ-xx)
  → sql/03_validation_checks.sql ......... control totals
  → sql/04_analysis_questions.sql ........ 20 business questions + insights
  → sql/05_views_for_excel.sql ........... vw_sales_lines, vw_region_month_target, vw_returns_detail,
                                           vw_customer_summary (RFM), vw_kpi_headline
  → python/export_views.py → outputs/cleaned_data/*.csv
  → python/build_dashboard.py → excel/KartNova_Dashboard.xlsx
  → python/report_charts.py, build_slides.py → outputs/charts/, outputs/report/
```

## How to reproduce (macOS, ~10 minutes)
**Requirements:** MySQL 8.x or newer, Python 3.10+, Microsoft Excel. Tested on MySQL 9 (26.7) + Python 3.14 on macOS.

```bash
# 1. Python environment
python3 -m venv .venv && .venv/bin/pip install -r python/requirements.txt

# 2. MySQL login stored outside the repo (prompts for the password once) and LOCAL INFILE on
mysql_config_editor set --login-path=kartnova --host=localhost --user=root --password
mysql --login-path=kartnova -e "SET PERSIST local_infile = 1;"

# 3. Stage the .xlsx sources, then load. Edit the folder path in sql/01_load_raw_data.sql first (Find & Replace).
.venv/bin/python python/xlsx_to_staging_csv.py
mysql --login-path=kartnova --local-infile=1 < sql/00_create_database.sql
mysql --login-path=kartnova --local-infile=1 < sql/01_load_raw_data.sql

# 4. Clean, validate, analyse, build views
mysql --login-path=kartnova kartnova < sql/02_cleaning_TODO.sql
mysql --login-path=kartnova kartnova < sql/03_validation_checks.sql      # compare with the table below
mysql --login-path=kartnova kartnova < sql/04_analysis_questions.sql
mysql --login-path=kartnova kartnova < sql/05_views_for_excel.sql

# 5. Exports, dashboard, report charts, slides, pandas reconciliation
.venv/bin/python python/export_views.py
.venv/bin/python python/build_dashboard.py
.venv/bin/python python/report_charts.py
.venv/bin/python python/build_slides.py
.venv/bin/jupyter nbconvert --to notebook --execute --inplace python/stretch_pandas_pipeline.ipynb
```
Optional Day-1 helpers: `python/combine_orders_raw.py` (one raw CSV for Excel for Mac Power Query, which cannot read folders),
`python/day1_profile_to_excel.py` (Profiling_Day1 sheet), `sql/day1_profiling.sql`, `sql/day2_manual_checks.sql` (12 spot-checks).

## Control totals – all met
| Check | Expected | Actual |
|---|---|---|
| Staged order rows | 27,178 | 27,178 ✅ |
| Clean order lines / distinct orders | 24,175 / 15,036 | 24,175 / 15,036 ✅ |
| Products / stores | 240 / 16 | 240 / 16 ✅ |
| Customer IDs / real people | 7,150 / 7,020 | 7,150 / 7,020 ✅ |
| Returns | 1,383 | 1,383 ✅ |
| Net sales before refunds | ≈ ₹469.5 L (±1 %) | ₹468.75 L (−0.16 %) ✅ |
| Refunds | ≈ ₹30.1 L (±1 %) | ₹30.36 L (+0.70 %) ✅ |
| pandas pipeline vs MySQL | – | ₹0.00 difference per region-month ✅ |

Full output: [`outputs/report/day2_validation_output.txt`](outputs/report/day2_validation_output.txt)

## Data quality
**54 issues** logged with example, row count, rule, tool and verification in [`docs/03_Data_Cleaning_Log.md`](docs/03_Data_Cleaning_Log.md), e.g.
4 order-file layouts (South headers + BOM, East semicolons) · 6 date formats incl. **Pune US dates Aug-25 → Jan-26** · discounts as `10%` / `0.1` / `10` ·
prices as `Rs. 1,299` / `₹1,299.00` · footers, repeated headers, QA test orders · 2,925 superseded order versions (**latest file wins**) ·
~130 duplicate customer registrations · catalogue price revisions and swapped cost/MRP · 28 return-reason spellings · returns log overrides order status.
Principles: never delete silently (flag instead), one rule in one place, every rule tagged with its DQ-ID.

## Repository structure
```
├── README.md
├── docs/            00 stakeholder inputs · 01 brief · 02 data dictionary · 03 cleaning log · 04 report template
│                    05 Copilot prompt log · 06 presentation guide · 07 Power BI guide
├── raw_data/        READ-ONLY source exports (54 files)
├── sql/             00 → 05 pipeline · day1_profiling.sql · day2_manual_checks.sql · Questions 1-20.sql (working file)
├── python/          staging, export, dashboard, charts, slides scripts · stretch_pandas_pipeline.ipynb
├── excel/           KartNova_Dashboard.xlsx (+ template, Day-1 Power Query profiling workbook)
└── outputs/         staging_csv/ · cleaned_data/ (view exports) · charts/ · report/ (report, slides, validation output)
```

## How we worked
- **Git:** one branch and pull request per day (`Day-1` … `Day-4`), merged into `main`; release **v1.0**.
- **GitHub Copilot as pair programmer, not oracle:** [`docs/05_Copilot_Prompt_Log.md`](docs/05_Copilot_Prompt_Log.md) records 15 prompts and 16 errors caught by
  checking the output against counts (e.g. decimals dropped by `CAST(REGEXP_REPLACE())`, margin overstated by NULL costs, `lines` as a reserved word).
- **Security:** no passwords in the repo – MySQL credentials live in `~/.mylogin.cnf` (encrypted, outside the repo).

## Team & credits
ifawazkhan – Analytics Bootcamp capstone, December 2026. Kit and synthetic data by the bootcamp instructors.
*KartNova Retail and all its people, brands and data are fictional and generated for teaching.*
