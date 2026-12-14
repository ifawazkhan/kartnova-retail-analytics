# KartNova Retail – FY 2025-26 Performance Review
*Prepared by: ifawazkhan (Analytics Bootcamp Team) · Date: 13 Dec 2026 · Data: FY 2025-26 (1 Apr 2025 – 31 Mar 2026)*
*For: Ananya Rao (Head of Sales & Growth) · cc Vikram Mehta, Sourav Das, Fatima Khan · KartNova Retail is a fictional company; all data is synthetic.*

> **One-line answer:** FY 2025-26 delivered **₹438.4 L net sales after refunds – 99.1 % of target** – but profit is concentrated in Fashion,
> discounts turn a third of Electronics sales into losses, and the fast-growing East is held back by a broken last mile.

## 1. Executive summary
- **Sales:** ₹468.75 L net sales (₹438.4 L after ₹30.36 L refunds) from 14,141 orders – **99.1 % of the ₹442.2 L target**. The miss (₹3.8 L) is entirely **North (90.3 %, missed all 12 months)**; East beat target every month (108.1 %).
- **Profit:** gross margin 19.7 %. **Fashion is 22 % of sales but 46 % of gross profit**; Electronics is 40 % of sales at a **4.1 % margin**, and 2,255 lines (85 % Electronics) were sold **below cost – ₹5.8 L lost**.
- **Customers:** 885 Champions (18.5 % of buyers) bring **46 % of customer sales**; loyalty members buy more **often** (Platinum 7.5 orders/yr vs 1.9) but not bigger baskets. **379 high-value customers (₹53.8 L last year) have gone quiet for ~6 months.**
- **Returns & logistics:** 7.9 % of online lines are returned (Fashion 19.6 %, mostly size/fit). **Sourav is right: the East has 3.6× the transit damage (3.4 vs 0.9 per 100 deliveries) and takes 2 days longer (6.1 vs 4.1)** – with the same product mix, so it is logistics, not products.
- **COD:** COD loses **20.1 % of its order value** to cancellation and refusal (RTO 10.9 %) vs 4.3 % for prepaid – **₹10.1 L more lost than if those orders were prepaid**. Keep COD, but price and filter it.

## 2. Headline KPIs
| KPI | Value | Note |
|---|---|---|
| Net sales (before refunds) | **₹468.75 lakh** | Excl. Cancelled & RTO lines and shipping (Q1) |
| Refunds | **₹30.36 lakh** | 1,383 returns from the warehouse log (6.5 % of net sales) |
| Net sales after refunds | **₹438.40 lakh** | Basis for target tracking (Q4) |
| Orders / AOV | **14,141 / ₹3,315** | 32,092 units |
| Gross margin % | **19.7 %** | On lines with a known cost; 3 SKUs (₹23.7 L sales) have no cost in the catalogue |
| Return rate | **7.9 %** | Returned ÷ delivered online lines (Q14) |
| Target achievement | **99.1 %** | ₹438.4 L vs ₹442.2 L (Q4) |

## 3. Findings
### 3.1 Sales trend and seasonality
![Monthly net sales](../charts/monthly_net_sales_python.png)

**October was the peak at ₹68.7 L – 1.76× an average month (₹39.1 L)**, and Oct–Jan delivered 43 % of the year. Month-on-month growth swings from
+107 % to −31 %, but the 3-month moving average shows a real upward trend: **March was 24 % above April** and the year ended at ~₹39 L/month (Q2, Q19).
*So what:* plan FY 2026-27 on a ~₹39 L monthly base plus a separate festive uplift – do not extrapolate October's growth.

### 3.2 Regions vs targets
![Region vs target](../charts/report_region_target.png)

| Region | Target (₹ L) | Actual after refunds (₹ L) | Achievement | Months missed | H2 vs H1 growth |
|---|---|---|---|---|---|
| North | 123.66 | 111.63 | **90.3 %** | **12 / 12** | +17.8 % |
| South | 137.13 | 136.26 | 99.4 % | 9 / 12 | +29.5 % |
| East | 56.33 | 60.91 | **108.1 %** | **0 / 12** | **+74.8 %** |
| West | 125.08 | 129.60 | 103.6 % | 10 / 12 | +59.1 % |

North's ₹12.0 L gap explains the whole company miss. North also grew slowest and its first-time buyers halved in H2 (810 → 401, Q13),
so its problem is **customer acquisition**, not basket size. West made its year in Oct–Nov (126 % / 119 %). East grew fastest from the smallest base (Q3, Q4).

### 3.3 Channels
The **App rose from 33.0 % of net sales in Q1 to 43.6 % in Q4**, overtaking the Website in Q2, mostly at the Website's expense; Stores fell to 18.5 % in Q4.
Every region moved to the App, the East fastest (+17 pts). Website and App deliver in the same time, so delivery fixes are regional, not channel-specific (Q5, Q17).

### 3.4 Categories, discounts and margin
![Category margin](../charts/report_category_margin.png)
![Discount vs margin](../charts/report_discount_margin.png)

- Fashion ₹40.0 L gross margin (41.4 %), Beauty the best rate (48.6 %) but only 4.7 % of sales; Electronics ₹185 L of sales for ₹7.65 L margin (Q7).
- The top SKU, **Zentro A15 5G (256GB), is 7 % of all sales (₹34 L from 170 units)**; 7 of the top-10 revenue SKUs are electronics (Q6).
- **Margin turns negative above 20 % discount company-wide, and already at 11–20 % for Electronics (−5.9 %) and Grocery (−3.1 %)**; Beauty never goes negative (Q9).
- **2,255 lines sold below cost = ₹5.83 L loss**; Electronics ₹4.98 L; October alone ₹3.07 L (Q8).

### 3.5 Customers and loyalty
![RFM](../charts/report_rfm.png)

- 4,782 real customers (duplicate registrations merged). **Top 10 % = 41.9 % of customer sales**; 80 % of sales come from the top 38 % (Q10).
- **Repeat rate 61.9 %**; repeaters bring 86.9 % of sales. The biggest leak is after the first order – 1,820 people bought once (Q12).
- Loyalty works on **frequency**: Platinum 7.47 orders/customer vs 1.93 for non-members, AOV flat at ₹3,166–3,424; 92 % of Platinum members bought this year vs 57 % of non-members (Q11). *Caveat:* tiers are awarded for spend, so this shows association, not proof that the programme causes the behaviour.
- RFM: 885 Champions (₹209 L), **379 At-risk high-value customers (₹53.8 L, last order ~173 days ago)**, 1,104 Lost one-time buyers (Q20).

### 3.6 Returns, RTO and delivery
![East logistics](../charts/report_east_logistics.png)

- **Return rate 7.9 %**; **Fashion 19.6 %** (61 % size/fit = 466 returns, ₹9.6 L refunds). "Damaged in transit" is a top-2 reason in 5 of 8 categories (Q14).
- **East: 3.41 damaged returns per 100 deliveries vs ~0.93 elsewhere (3.6×)**; 29.8 % of WH-KOL returns are damage vs 12–13 % at the other warehouses.
  The East's category mix is the same as other regions, yet it is 3–5× worse in *every* category – even Fashion – so the cause is courier handling, not fragile products (Q15).
- **East deliveries take 6.1 days vs 4.1** elsewhere; 23.6 % take more than a week (0 % elsewhere) (Q17).
- **East refunds 10.3 % of its net sales vs 5.2–6.8 % elsewhere**; damage is its #1 refund reason (₹2.47 L) (Q18).

### 3.7 Cash-on-delivery
![COD](../charts/report_cod.png)

COD is 16 % of online order value but **48 % of online losses**: 20.1 % of COD value is lost (9.2 % cancelled + **10.9 % RTO**) vs 4.3 % for prepaid modes;
237 COD parcels were refused vs 57 for all prepaid modes combined. Excess loss vs prepaid ≈ **₹10.1 L**, before two-way shipping on RTO.
COD still delivers ₹51 L of completed sales and the East relies on it most (23 % of online lines) – so **control** COD rather than remove it (Q16).

## 4. Recommendations for FY 2026-27
| # | Recommendation | Evidence | Estimated impact (₹ / year) | Owner |
|---|---|---|---|---|
| 1 | **Fix the East last mile:** audit/replace the East courier, add protective packing for Electronics & Sports, consider a second fulfilment point for Bihar/Odisha/Assam. Target: national damage rate (~0.9 per 100) and ≤ 4.5 delivery days. | Q15, Q17, Q18: 3.6× damage, +2 days, refunds 10.3 % of sales | **₹1.8 L** fewer damage refunds (64 excess returns) – rising with East's +75 % growth; up to **₹3.1 L** if East refunds fall to the other regions' 5.8 % | Sourav Das |
| 2 | **Category discount guardrails:** max 10 % on Electronics & Grocery, 20 % Books, 30 % Home/Sports/Toys, 40 % Fashion; use partner-funded bank offers / no-cost EMI instead of deeper Electronics discounts. | Q8, Q9: margin < 0 above the caps; 2,255 lines below cost | Up to **₹5.5 L** below-cost loss avoided (Electronics ₹4.98 L + Grocery ₹0.53 L) – upper bound, some sales may not happen without the discount | Vikram Mehta + Ananya Rao |
| 3 | **Control COD:** ₹49 COD fee or prepaid discount, OTP/WhatsApp confirmation before dispatch, block COD for repeat-RTO pincodes/customers and above a value threshold. | Q16: 20.1 % of COD value lost vs 4.3 % prepaid | **₹6.4 L** net sales kept if COD failure halves (20 % → 10 %), plus shipping on ~120 fewer RTO parcels | Sourav Das + Ananya Rao |
| 4 | **Fix Fashion fit:** size guide and fit finder on product pages, "runs small/large" review tags, start with UrbanThread jeans and blazers (top SKUs). | Q14: 466 size/fit returns, ₹9.6 L refunds | **₹4.8 L** refunds avoided if size/fit returns halve, plus return shipping | Category head – Fashion |
| 5 | **Retention programme:** (a) win back the 379 At-risk customers with personal offers – check East delivery experience first; (b) 30-day second-order voucher for first-time buyers; (c) Silver → Gold upgrade path. | Q10–Q12, Q20 | **₹12–18 L**: one third of At-risk returning ≈ ₹18 L; 20 % of 1,820 one-time buyers placing one more order ≈ ₹12 L | Fatima Khan |

**Also:** reset or explain North's target (missed every month; acquisition halved in H2) – a joint review by Ananya and Vikram before FY 2026-27 targets are set.
**Total opportunity ≈ ₹30–38 L a year (6–8 % of net sales)**, of which #1–#4 (₹18–20 L) are mostly cost and loss avoidance under KartNova's control.

## 5. Data quality & limitations
- **54 issues logged** in [`docs/03_Data_Cleaning_Log.md`](../../docs/03_Data_Cleaning_Log.md): 4 order-file layouts, 6 date formats (incl. Pune US dates Aug-25 → Jan-26), discounts in 3 scales,
  2,925 superseded/duplicate order versions, ~130 duplicate customer registrations, 28 return-reason spellings. Every rule is in `sql/02_cleaning_TODO.sql` with its DQ-ID; rows are flagged, not deleted.
- **Control totals all met:** 24,175 lines · 15,036 orders · 7,150 customer IDs / 7,020 people · 240 products · 1,383 returns; net sales −0.16 % and refunds +0.70 % vs the kit (±1 % tolerance).
  An independent pandas pipeline reproduces MySQL to ₹0.00 per region-month.
- **Judgement calls:** quantity 0/blank → 1; discount "110 %" → 10 %; 155 blank prices filled with the catalogue MRP valid on the order date; 2 swapped cost/MRP rows corrected;
  the returns log overrides order status (133 lines → Returned).
- **Limitations:** 3 SKUs have no cost (₹23.7 L sales excluded from margin – incl. the #3 SKU, Brewmate Induction Cooktop); 105 order lines from 96 customers not in the CRM;
  no courier/pincode-level logistics data, shipping costs or marketing spend, so ₹ impacts are **estimates of net sales / refunds**, not profit after operating costs;
  only one financial year, so H2-vs-H1 growth includes seasonality.

## 6. Appendix
- **How to reproduce:** see the [README](../../README.md) – scripts `sql/00` → `05`, then `python/export_views.py` and `python/build_dashboard.py`.
- **Dashboard:** [`excel/KartNova_Dashboard.xlsx`](../../excel/KartNova_Dashboard.xlsx) (4 filters, 6 KPIs, 5 charts); Power BI guide [`docs/07_PowerBI_Guide.md`](../../docs/07_PowerBI_Guide.md).
- **Query index:**

| Section | Questions | File |
|---|---|---|
| 3.1 Trend | Q2, Q19 | `sql/04_analysis_questions.sql` |
| 3.2 Regions & targets | Q3, Q4, Q13 | 〃 |
| 3.3 Channels | Q5 | 〃 |
| 3.4 Products, discounts, margin | Q6–Q9 | 〃 |
| 3.5 Customers | Q10–Q12, Q20 | 〃 |
| 3.6 Returns & delivery | Q14, Q15, Q17, Q18 | 〃 |
| 3.7 COD | Q16 | 〃 |
| KPIs | Q1, `vw_kpi_headline` | `sql/04…`, `sql/05_views_for_excel.sql` |
| Charts in this report | – | `python/report_charts.py` (asserts tie each chart to the SQL answer) |
