# 07 · Power BI dashboard (Windows VM)

Power BI Desktop is Windows-only, so it runs in the VM and reads the same view exports as Excel –
**one version of the truth**: every number must equal `sql/04_analysis_questions.sql` and the Excel dashboard.

## 1. Get the data
1. Refresh the exports on the Mac: `.venv/bin/python python/export_views.py` → `outputs/cleaned_data/*.csv`.
2. Share the repo folder with the VM (or copy `outputs/cleaned_data/`).
3. Power BI › **Get data › Text/CSV** → load `vw_sales_lines`, `vw_region_month_target`, `vw_returns_detail`,
   `vw_customer_summary`, `vw_kpi_headline`. In Power Query set types: dates = Date, amounts = Decimal, `*_pct` = Decimal.

## 2. Model
Create a small **Calendar** table (`CALENDAR(DATE(2025,4,1), DATE(2026,3,31))` + `Month = FORMAT([Date],"mmm-yy")`)
and relate `Calendar[Date]` → `vw_sales_lines[order_date]` and → `vw_region_month_target[month_start]`.
Add a **Region** table (`DISTINCT(vw_sales_lines[region])`) related to sales, targets and returns so one slicer filters all three.

## 3. Measures (DAX) – same definitions as SQL
```DAX
Net Sales      = CALCULATE(SUM(vw_sales_lines[net_amount]), vw_sales_lines[counts_as_sale] = 1)
Orders         = CALCULATE(DISTINCTCOUNT(vw_sales_lines[order_id]), vw_sales_lines[counts_as_sale] = 1)
AOV            = DIVIDE([Net Sales], [Orders])
Gross Margin % = DIVIDE(CALCULATE(SUM(vw_sales_lines[gross_margin]), vw_sales_lines[counts_as_sale] = 1, NOT ISBLANK(vw_sales_lines[cost_amount])),
                        CALCULATE([Net Sales], NOT ISBLANK(vw_sales_lines[cost_amount])))
Return Rate %  = DIVIDE(CALCULATE(COUNTROWS(vw_sales_lines), vw_sales_lines[order_status] = "Returned", vw_sales_lines[channel] IN {"Website","App"}),
                        CALCULATE(COUNTROWS(vw_sales_lines), vw_sales_lines[order_status] IN {"Delivered","Returned"}, vw_sales_lines[channel] IN {"Website","App"}))
Target %       = DIVIDE(SUM(vw_region_month_target[net_after_refunds_inr]), SUM(vw_region_month_target[target_inr]))
```
Check (no filters): 468.75 L · 14,141 · Rs 3,315 · 19.7 % · 7.9 % · 99.1 %.

## 4. Page layout (mirror the Excel dashboard)
6 cards · Chart 1 monthly net after refunds vs target (line + clustered column) · Chart 2 region + achievement % ·
Chart 3 100 % stacked channel by quarter · Chart 4 category net sales + margin % · Chart 5 returns by warehouse × reason ·
slicers Region, Month, Channel, Category. Titles state the insight (see `excel/KartNova_Dashboard.xlsx`).
Save as `excel/KartNova_Dashboard.pbix` and a screenshot to `outputs/charts/dashboard_powerbi.png`.
