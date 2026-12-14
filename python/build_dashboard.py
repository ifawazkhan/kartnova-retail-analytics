"""Build excel/KartNova_Dashboard.xlsx (Day 3, dashboard v1) from the exported views.

Formula-driven dashboard: 4 dropdown filters (Region, Month, Channel, Category) feed SUMIFS formulas on the
'Calc' sheet, which feed 6 KPI cards and 5 native Excel charts. Works in Excel for Mac (no Power Pivot needed)
and is fully reproducible: rerun after `python/export_views.py` to refresh.

Every number follows the SQL definitions in sql/04_analysis_questions.sql:
  net sales = lines not Cancelled/RTO · margin % only where cost is known · return rate = returned / delivered
  online lines · target achievement = (net sales - refunds, by ORDER month) / target.

Run from the repo root:  .venv/bin/python python/build_dashboard.py
"""
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "outputs" / "cleaned_data"
WORKBOOK = ROOT / "excel" / "KartNova_Dashboard.xlsx"
TEMPLATE = ROOT / "excel" / "KartNova_Dashboard_TEMPLATE.xlsx"

NAVY, TEAL, ORANGE, GREY = "1F3A5F", "1C8C8C", "E07A1F", "8A94A6"
MONTHS = ["Apr-25", "May-25", "Jun-25", "Jul-25", "Aug-25", "Sep-25",
          "Oct-25", "Nov-25", "Dec-25", "Jan-26", "Feb-26", "Mar-26"]
REGIONS = ["North", "South", "East", "West"]
CHANNELS = ["Website", "App", "Store"]
QUARTERS = ["Q1", "Q2", "Q3", "Q4"]
REASONS = ["Damaged in transit", "Size/fit issue", "Quality not as expected", "Changed mind",
           "Wrong item delivered", "Late delivery"]
WAREHOUSES = ["WH-DEL", "WH-BLR", "WH-KOL", "WH-MUM"]


# ----------------------------------------------------------------------------- data prep
def load():
    s = pd.read_csv(DATA / "vw_sales_lines.csv", encoding="utf-8-sig", dtype={"customer_id": str})
    s["month_label"] = pd.to_datetime(s["month_start"]).dt.strftime("%b-%y")
    counted = s["counts_as_sale"] == 1
    # distinct-order helpers: each counted line carries 1/n of its order, so SUMIFS returns a distinct count
    s["order_w"] = 0.0
    s.loc[counted, "order_w"] = 1 / s[counted].groupby("order_id")["order_id"].transform("size")
    s["order_cat_w"] = 0.0
    s.loc[counted, "order_cat_w"] = 1 / s[counted].groupby(["order_id", "category"])["order_id"].transform("size")
    s["has_cost"] = s["cost_amount"].notna().astype(int)
    online = s["channel"].isin(["Website", "App"])
    s["delivered_online"] = (online & s["order_status"].isin(["Delivered", "Returned"])).astype(int)
    s["returned_online"] = (online & (s["order_status"] == "Returned")).astype(int)
    keep = ["order_id", "line_no", "order_date", "month_label", "fiscal_quarter", "region", "store_code", "channel",
            "payment_mode", "order_status", "sku", "product_name", "category", "customer_id", "loyalty_tier",
            "quantity", "unit_price", "discount_pct", "net_amount", "cost_amount", "gross_margin", "counts_as_sale",
            "has_cost", "order_w", "order_cat_w", "delivered_online", "returned_online"]
    s = s[keep]

    r = pd.read_csv(DATA / "vw_returns_detail.csv", encoding="utf-8-sig")
    r["order_month_label"] = pd.to_datetime(r["order_month"]).dt.strftime("%b-%y")
    r = r[["return_id", "return_date", "order_id", "order_month_label", "region", "channel", "warehouse",
           "sku", "category", "return_reason", "item_condition", "refund_amount"]]

    t = pd.read_csv(DATA / "vw_region_month_target.csv", encoding="utf-8-sig")
    t = t[["region", "month_start", "month_label", "net_sales_inr", "refunds_inr", "net_after_refunds_inr",
           "target_inr", "achievement_pct"]]
    t["target_lakh"] = t["target_inr"] / 1e5
    return s, r, t


def write_table(ws, df, note):
    ws["A1"] = note
    ws["A1"].font = Font(italic=True, color=GREY)
    ws.append(list(df.columns))
    for c in ws[2]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
    for row in df.itertuples(index=False):
        ws.append([None if pd.isna(v) else v for v in row])
    ws.freeze_panes = "A3"
    for i, col in enumerate(df.columns, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(10, min(28, len(col) + 2))
    return {col: f"'{ws.title}'!${get_column_letter(i)}$3:${get_column_letter(i)}${len(df) + 2}"
            for i, col in enumerate(df.columns, 1)}


# ----------------------------------------------------------------------------- formulas
def sumifs(sum_rng, *pairs):
    return f"SUMIFS({sum_rng}," + ",".join(f"{a},{b}" for a, b in pairs) + ")"


def build():
    sales, returns, targets = load()
    wb = openpyxl.load_workbook(WORKBOOK if WORKBOOK.exists() else TEMPLATE)
    for name in ["Sales", "Returns", "Targets", "Lists"]:
        if name in wb.sheetnames:
            del wb[name]
    if "Targets_Long" in wb.sheetnames:
        del wb["Targets_Long"]

    S = write_table(wb.create_sheet("Sales"), sales,
                    "Source: vw_sales_lines (MySQL) + helper columns. Refresh: python/export_views.py then python/build_dashboard.py")
    R = write_table(wb.create_sheet("Returns"), returns, "Source: vw_returns_detail (MySQL)")
    T = write_table(wb.create_sheet("Targets"), targets,
                    "Source: vw_region_month_target (MySQL) - targets unpivoted from the wide Finance file, Rs lakh -> Rs")

    # Lists for the dropdowns
    li = wb.create_sheet("Lists")
    lists = {"Region": ["All"] + REGIONS, "Month": ["All"] + MONTHS, "Channel": ["All"] + CHANNELS,
             "Category": ["All"] + sorted(sales["category"].unique())}
    for j, (k, vals) in enumerate(lists.items(), 1):
        li.cell(1, j, k).font = Font(bold=True)
        for i, v in enumerate(vals, 2):
            li.cell(i, j, v)
    li.sheet_state = "hidden"

    # ------------------------------------------------------------------ Dashboard: filters + KPI cards
    d = wb["Dashboard"]
    d._charts = []                  # rebuild-safe: drop charts from a previous run instead of stacking duplicates
    for rng in ["B3:Y3", "B10:M24", "N10:Y24", "B26:I40", "J26:Q40", "R26:Y40"]:
        if rng in [str(m) for m in d.merged_cells.ranges]:
            d.unmerge_cells(rng)
    for row in d["B10:Y40"]:
        for c in row:
            c.value, c.fill = None, PatternFill()
    d["B3"].value = None

    yellow = PatternFill("solid", fgColor="FFF4CC")
    thin = Border(*(Side(style="thin", color="C9CED6"),) * 4)
    filt = {"Region": ("B3", "C3:E3"), "Month": ("F3", "G3:I3"), "Channel": ("J3", "K3:M3"), "Category": ("N3", "O3:Q3")}
    for j, (k, (lab, val)) in enumerate(filt.items(), 1):
        d[lab] = f"{k} ▾"
        d[lab].font = Font(bold=True, color=NAVY)
        d[lab].alignment = Alignment(horizontal="right")
        d.merge_cells(val)
        cell = d[val.split(":")[0]]
        cell.value, cell.fill, cell.border = "All", yellow, thin
        cell.font = Font(bold=True)
        col = get_column_letter(j)
        dv = DataValidation(type="list", formula1=f"=Lists!${col}$2:${col}${len(lists[k]) + 1}", allow_blank=False)
        d.add_data_validation(dv)
        dv.add(cell)
    d["R3"] = "Pick a value in the yellow boxes (or 'All'); every KPI and chart updates. Target % uses Region + Month only."
    d["R3"].font = Font(italic=True, size=9, color=GREY)

    # ------------------------------------------------------------------ Calc sheet
    c = wb["Calc"]
    c.delete_rows(1, c.max_row)
    c["A1"] = "Calculation sheet - SUMIFS driven by the Dashboard filters. Do not type here; hide before presenting."
    c["A1"].font = Font(italic=True, color=GREY)
    c["A3"], c["A4"], c["A5"], c["A6"] = "crit_region", "crit_month", "crit_channel", "crit_category"
    c["B3"] = '=IF(Dashboard!$C$3="All","*",Dashboard!$C$3)'
    c["B4"] = '=IF(Dashboard!$G$3="All","*",Dashboard!$G$3)'
    c["B5"] = '=IF(Dashboard!$K$3="All","*",Dashboard!$K$3)'
    c["B6"] = '=IF(Dashboard!$O$3="All","*",Dashboard!$O$3)'
    cr, cm, cc, ck = "Calc!$B$3", "Calc!$B$4", "Calc!$B$5", "Calc!$B$6"

    def sales_f(col, extra=(), region=cr, month=cm, channel=cc, cat=ck, counted=True):
        pairs = [(S["region"], region), (S["month_label"], month), (S["channel"], channel), (S["category"], cat)]
        if counted:
            pairs.insert(0, (S["counts_as_sale"], 1))
        return sumifs(S[col], *pairs, *extra)

    def refund_f(region=cr, month=cm, channel=cc, cat=ck):
        return sumifs(R["refund_amount"], (R["region"], region), (R["order_month_label"], month),
                      (R["channel"], channel), (R["category"], cat))

    def target_f(region=cr, month=cm):
        return sumifs(T["target_inr"], (T["region"], region), (T["month_label"], month))

    # KPI block
    kpi = {
        "net_sales": sales_f("net_amount"),
        "orders": f'IF(Dashboard!$O$3="All",{sales_f("order_w")},{sales_f("order_cat_w")})',
        "margin_num": sales_f("gross_margin", [(S["has_cost"], 1)]),
        "margin_den": sales_f("net_amount", [(S["has_cost"], 1)]),
        "returned": sales_f("returned_online", counted=False),
        "delivered": sales_f("delivered_online", counted=False),
        "refunds": refund_f(),
        "target": target_f(),
        "sales_for_target": sales_f("net_amount", channel='"*"', cat='"*"'),
        "refunds_for_target": refund_f(channel='"*"', cat='"*"'),
    }
    c["D2"] = "KPI inputs"
    c["D2"].font = Font(bold=True)
    for i, (k, f) in enumerate(kpi.items(), 3):
        c.cell(i, 4, k)
        c.cell(i, 5, "=" + f)
    K = {k: f"Calc!$E${i}" for i, k in enumerate(kpi, 3)}

    cards = {
        "B6": (f"={K['net_sales']}/100000", '"₹ "#,##0.00" L"'),
        "F6": (f"=ROUND({K['orders']},0)", "#,##0"),
        "J6": (f"=IFERROR({K['net_sales']}/{K['orders']},0)", '"₹ "#,##0'),
        "N6": (f"=IFERROR({K['margin_num']}/{K['margin_den']},0)", "0.0%"),
        "R6": (f'=IFERROR({K["returned"]}/{K["delivered"]},"n/a")', "0.0%"),
        "V6": (f'=IFERROR(({K["sales_for_target"]}-{K["refunds_for_target"]})/{K["target"]},"n/a")', "0.0%"),
    }
    subtitles = {"B9": "excl. Cancelled & RTO, before refunds", "F9": "distinct orders", "J9": "net sales / orders",
                 "N9": "lines with known cost", "R9": "returned / delivered online lines",
                 "V9": "after refunds vs Finance target"}
    for ref, (f, fmt) in cards.items():
        d[ref] = f
        d[ref].number_format = fmt
        d[ref].font = Font(bold=True, size=20, color=NAVY)
        d[ref].alignment = Alignment(horizontal="center", vertical="center")
    for ref, txt in subtitles.items():
        d[ref] = txt
        d[ref].font = Font(italic=True, size=8, color=GREY)

    # ------------------------------------------------------------------ chart tables on Calc
    row = 16

    def table(title, header, rows):
        nonlocal row
        c.cell(row, 1, title).font = Font(bold=True, color=NAVY)
        for j, h in enumerate(header, 1):
            c.cell(row + 1, j, h).font = Font(bold=True)
        for i, r in enumerate(rows, row + 2):
            for j, v in enumerate(r, 1):
                c.cell(i, j, v)
        top = row + 1
        row += len(rows) + 4
        return top, top + len(rows)

    # 1. monthly net sales (after refunds) vs target
    t1 = table("Chart 1 - monthly net sales after refunds vs target (Rs lakh)", ["Month", "Net after refunds", "Target"],
               [[m, f"=({sales_f('net_amount', month=f'\"{m}\"')}-{refund_f(month=f'\"{m}\"')})/100000",
                 f"={target_f(month=f'\"{m}\"')}/100000"] for m in MONTHS])
    # 2. region net sales (after refunds) + achievement %
    t2 = table("Chart 2 - region net sales after refunds (Rs lakh) and achievement %",
               ["Region", "Net after refunds", "Achievement %"],
               [[g, f"=({sales_f('net_amount', region=f'\"{g}\"')}-{refund_f(region=f'\"{g}\"')})/100000",
                 f"=IFERROR(({sales_f('net_amount', region=f'\"{g}\"', channel='\"*\"', cat='\"*\"')}"
                 f"-{refund_f(region=f'\"{g}\"', channel='\"*\"', cat='\"*\"')})/{target_f(region=f'\"{g}\"')},0)"]
                for g in REGIONS])
    # 3. channel mix by fiscal quarter (net sales, plotted 100% stacked)
    t3 = table("Chart 3 - channel net sales by fiscal quarter (Rs lakh)", ["Quarter"] + CHANNELS,
               [[q] + [f"={sales_f('net_amount', [(S['fiscal_quarter'], f'\"{q}\"')], channel=f'\"{ch}\"')}/100000"
                       for ch in CHANNELS] for q in QUARTERS])
    # 4. category net sales + margin %
    cats = sorted(sales["category"].unique())
    t4 = table("Chart 4 - category net sales (Rs lakh) and gross margin %", ["Category", "Net sales", "Margin %"],
               [[k, f"={sales_f('net_amount', cat=f'\"{k}\"')}/100000",
                 f"=IFERROR({sales_f('gross_margin', [(S['has_cost'], 1)], cat=f'\"{k}\"')}"
                 f"/{sales_f('net_amount', [(S['has_cost'], 1)], cat=f'\"{k}\"')},0)"] for k in cats])
    # 5. return reasons by warehouse (counts)
    t5 = table("Chart 5 - returns by warehouse and reason (count)", ["Warehouse"] + REASONS,
               [[w] + [f"=COUNTIFS({R['warehouse']},\"{w}\",{R['return_reason']},\"{rs}\",{R['region']},{cr},"
                       f"{R['order_month_label']},{cm},{R['channel']},{cc},{R['category']},{ck})" for rs in REASONS]
                for w in WAREHOUSES])
    c.column_dimensions["A"].width = 26
    c.column_dimensions["D"].width = 20
    for col in "BCDEFG":
        c.column_dimensions[col].width = max(c.column_dimensions[col].width or 0, 16)

    # ------------------------------------------------------------------ charts
    def ref(col, rows, header=True):
        return Reference(c, min_col=col, min_row=rows[0] if header else rows[0] + 1, max_row=rows[1])

    # Chart 1: columns + target line
    ch1 = BarChart()
    ch1.title = "October peaked at ₹68.7 L (1.76× an average month) – company 99.1% of target"
    ch1.add_data(ref(2, t1), titles_from_data=True)
    ch1.set_categories(ref(1, t1, header=False))
    ch1.y_axis.title = "₹ lakh"
    ch1.series[0].graphicalProperties.solidFill = NAVY
    ln1 = LineChart()
    ln1.add_data(ref(3, t1), titles_from_data=True)
    ln1.series[0].graphicalProperties.line.solidFill = ORANGE
    ln1.series[0].graphicalProperties.line.width = 28000
    ch1 += ln1
    # Chart 2: region bars + achievement % on a second axis
    ch2 = BarChart()
    ch2.title = "North missed target all 12 months (90%); East beat it every month (108%)"
    ch2.add_data(ref(2, t2), titles_from_data=True)
    ch2.set_categories(ref(1, t2, header=False))
    ch2.y_axis.title = "₹ lakh"
    ch2.series[0].graphicalProperties.solidFill = TEAL
    ln2 = LineChart()
    ln2.add_data(ref(3, t2), titles_from_data=True)
    ln2.y_axis.axId = 200
    ln2.y_axis.title = "Achievement %"
    ln2.y_axis.number_format = "0%"
    ln2.y_axis.crosses = "max"
    ln2.series[0].graphicalProperties.line.solidFill = ORANGE
    ln2.series[0].marker.symbol = "circle"
    ch2 += ln2
    # Chart 3: 100% stacked columns
    ch3 = BarChart()
    ch3.type, ch3.grouping, ch3.overlap = "col", "percentStacked", 100
    ch3.title = "App overtook Website in Q2 – 44% of sales by Q4"
    for j in range(2, 2 + len(CHANNELS)):
        ch3.add_data(ref(j, t3), titles_from_data=True)
    ch3.set_categories(ref(1, t3, header=False))
    for s_, colr in zip(ch3.series, [GREY, TEAL, NAVY]):
        s_.graphicalProperties.solidFill = colr
    ch3.y_axis.number_format = "0%"
    # Chart 4: category bars + margin % line
    ch4 = BarChart()
    ch4.title = "Fashion: 22% of sales, 46% of profit · Electronics: 40% of sales, 4% margin"
    ch4.add_data(ref(2, t4), titles_from_data=True)
    ch4.set_categories(ref(1, t4, header=False))
    ch4.y_axis.title = "₹ lakh"
    ch4.series[0].graphicalProperties.solidFill = NAVY
    ln4 = LineChart()
    ln4.add_data(ref(3, t4), titles_from_data=True)
    ln4.y_axis.axId = 200
    ln4.y_axis.title = "Margin %"
    ln4.y_axis.number_format = "0%"
    ln4.y_axis.crosses = "max"
    ln4.series[0].graphicalProperties.line.solidFill = ORANGE
    ln4.series[0].marker.symbol = "circle"
    ch4 += ln4
    # Chart 5: stacked bars per warehouse
    ch5 = BarChart()
    ch5.type, ch5.grouping, ch5.overlap = "bar", "stacked", 100
    ch5.title = "WH-KOL (East): 30% of returns are damage in transit vs 12–13% elsewhere"
    for j in range(2, 2 + len(REASONS)):
        ch5.add_data(ref(j, t5), titles_from_data=True)
    ch5.set_categories(ref(1, t5, header=False))
    palette = ["C0392B", NAVY, TEAL, GREY, "7D5BA6", ORANGE]
    for s_, colr in zip(ch5.series, palette):
        s_.graphicalProperties.solidFill = colr

    # Readability: openpyxl >= 3.1 hides axes by default and smooths lines; switch both off.
    # Category charts (2, 4) show the % as markers only - a line between categories would suggest a trend.
    for ln, markers_only in [(ln1, False), (ln2, True), (ln4, True)]:
        for s_ in ln.series:
            s_.smooth = False
            if markers_only:
                s_.graphicalProperties.line.solidFill = None   # a line may have noFill OR solidFill, never both
                s_.graphicalProperties.line.noFill = True
                s_.marker.symbol, s_.marker.size = "circle", 8
                s_.marker.graphicalProperties.solidFill = ORANGE
                s_.marker.graphicalProperties.line.solidFill = ORANGE
    for chart in (ch1, ch2, ch3, ch4, ch5, ln1, ln2, ln4):
        chart.x_axis.delete = False
        chart.y_axis.delete = False
    ch1.y_axis.number_format = ch2.y_axis.number_format = ch4.y_axis.number_format = "#,##0"
    ch3.x_axis.title = "Fiscal quarter"
    ch5.x_axis.title = None
    for chart, anchor, w, h in [(ch1, "B10", 21, 8), (ch2, "N10", 21, 8),
                                (ch3, "B26", 14, 8.5), (ch4, "J26", 14, 8.5), (ch5, "R26", 14, 8.5)]:
        chart.width, chart.height = w, h
        chart.legend.position = "b"
        chart.legend.overlay = False
        chart.title.overlay = False
        d.add_chart(chart, anchor)

    d["B42"] = ("1) Net sales ₹468.8 L, 99.1% of target after refunds – North's ₹12 L gap is the whole miss.  "
                "2) Fashion earns 46% of gross profit; Electronics sells 40% of value at a 4% margin and loses money "
                "above 10% discount.  3) The East grows fastest (+75%) but has 3.6× the transit damage, 2 extra delivery "
                "days and the highest COD use – fix its last mile.")
    d["B42"].alignment = Alignment(wrap_text=True, vertical="top")
    d["B42"].font = Font(size=10, color=NAVY)

    wb.calculation.fullCalcOnLoad = True
    order = ["Start_Here", "Dashboard", "Calc", "Sales", "Returns", "Targets", "Profiling_Day1", "Lists"]
    wb._sheets = [wb[n] for n in order if n in wb.sheetnames]
    wb.active = wb.sheetnames.index("Dashboard")
    wb.save(WORKBOOK)
    print(f"Saved {WORKBOOK.relative_to(ROOT)}: Sales {len(sales):,} rows, Returns {len(returns):,}, Targets {len(targets)}")


if __name__ == "__main__":
    build()
