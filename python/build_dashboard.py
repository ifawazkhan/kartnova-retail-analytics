"""Build excel/KartNova_Dashboard.xlsx – presentation-grade dashboard (v2) from the exported views.

Layout (one screen, 6-column grid): header with a live "Showing: …" line · filter bar (Region, Month, Channel,
Category) · 6 KPI cards with context lines · 5 clean charts whose TITLES ARE FORMULAS and restate the insight for the
current filter · key-insights strip · footer. Everything is SUMIFS on the data sheets, so it works in Excel for Mac
without PivotTables, and every number follows the SQL definitions in sql/04_analysis_questions.sql:
  net sales = lines not Cancelled/RTO · margin % only where cost is known · return rate = returned / delivered
  online lines · target achievement = (net sales − refunds, by ORDER month) / target.

Run from the repo root (after python/export_views.py):  .venv/bin/python python/build_dashboard.py
"""
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.axis import ChartLines
from openpyxl.chart.data_source import StrRef
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, TwoCellAnchor
from openpyxl.drawing.text import CharacterProperties, Font as DrawingFont, Paragraph, ParagraphProperties
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "outputs" / "cleaned_data"
WORKBOOK = ROOT / "excel" / "KartNova_Dashboard.xlsx"
OUTPUT = WORKBOOK
TEMPLATE = ROOT / "excel" / "KartNova_Dashboard_TEMPLATE.xlsx"

# palette
NAVY, TEAL, ORANGE, RED, GREEN = "1F3A5F", "1C8C8C", "E07A1F", "C0392B", "1E8449"
INK, MUTED, LINE, BG, CARD = "26323F", "6B7685", "DDE2E8", "F3F5F8", "FFFFFF"
SOFT = ["A9B4C2", "C3CBD6", "D3D9E1", "8A94A6", "E1E5EB"]
FONT = "Calibri"

MONTHS = ["Apr-25", "May-25", "Jun-25", "Jul-25", "Aug-25", "Sep-25",
          "Oct-25", "Nov-25", "Dec-25", "Jan-26", "Feb-26", "Mar-26"]
REGIONS = ["North", "South", "East", "West"]
CHANNELS = ["Website", "App", "Store"]
QUARTERS = ["Q1", "Q2", "Q3", "Q4"]
REASONS = ["Damaged in transit", "Size/fit issue", "Quality not as expected", "Changed mind",
           "Wrong item delivered", "Late delivery"]
WAREHOUSES = [("WH-DEL", "North"), ("WH-BLR", "South"), ("WH-KOL", "East"), ("WH-MUM", "West")]


# ============================================================================= data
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
    s = s[["order_id", "line_no", "order_date", "month_label", "fiscal_quarter", "region", "store_code", "channel",
           "payment_mode", "order_status", "sku", "product_name", "category", "customer_id", "loyalty_tier",
           "quantity", "unit_price", "discount_pct", "net_amount", "cost_amount", "gross_margin", "counts_as_sale",
           "has_cost", "order_w", "order_cat_w", "delivered_online", "returned_online"]]

    r = pd.read_csv(DATA / "vw_returns_detail.csv", encoding="utf-8-sig")
    r["order_month_label"] = pd.to_datetime(r["order_month"]).dt.strftime("%b-%y")
    r = r[["return_id", "return_date", "order_id", "order_month_label", "region", "channel", "warehouse",
           "sku", "category", "return_reason", "item_condition", "refund_amount"]]

    t = pd.read_csv(DATA / "vw_region_month_target.csv", encoding="utf-8-sig")
    t = t[["region", "month_start", "month_label", "net_sales_inr", "refunds_inr", "net_after_refunds_inr",
           "target_inr", "achievement_pct"]]
    return s, r, t


def write_table(wb, name, df, note, position):
    ws = wb.create_sheet(name, position)
    ws.sheet_properties.tabColor = SOFT[0]
    ws["A1"] = note
    ws["A1"].font = Font(name=FONT, italic=True, color=MUTED)
    ws.append(list(df.columns))
    for row in df.itertuples(index=False):
        ws.append([None if pd.isna(v) else v for v in row])
    last = get_column_letter(len(df.columns))
    tbl = Table(displayName=f"tbl_{name}", ref=f"A2:{last}{len(df) + 2}")
    tbl.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True)
    ws.add_table(tbl)
    ws.freeze_panes = "A3"
    for i, col in enumerate(df.columns, 1):
        ws.column_dimensions[get_column_letter(i)].width = max(11, min(30, len(col) + 3))
    return {col: f"'{name}'!${get_column_letter(i)}$3:${get_column_letter(i)}${len(df) + 2}"
            for i, col in enumerate(df.columns, 1)}


def sumifs(sum_rng, *pairs):
    return f"SUMIFS({sum_rng}," + ",".join(f"{a},{b}" for a, b in pairs) + ")"


def q(text):
    return f'"{text}"'


# ============================================================================= chart styling helpers
def rich(size=9, color=MUTED, bold=False):
    props = CharacterProperties(sz=int(size * 100), b=bold, solidFill=color, latin=DrawingFont(typeface=FONT))
    return RichText(p=[Paragraph(pPr=ParagraphProperties(defRPr=props), endParaRPr=props)])


def no_line():
    return GraphicalProperties(ln=LineProperties(noFill=True))


def style_chart(ch, title_ref, legend=True):
    ch.title = Title(tx=Text(strRef=StrRef(f=title_ref)), overlay=False, txPr=rich(11, NAVY, True))
    ch.graphical_properties = GraphicalProperties(solidFill=CARD, ln=LineProperties(solidFill=LINE, w=9525))
    ch.plot_area.graphicalProperties = GraphicalProperties(noFill=True, ln=LineProperties(noFill=True))
    if legend:
        ch.legend.position = "b"
        ch.legend.overlay = False
        ch.legend.txPr = rich(9, MUTED)
    else:
        ch.legend = None
    for ax in (ch.x_axis, ch.y_axis):
        ax.delete = False
        ax.txPr = rich(9, MUTED)
        ax.title = None
        ax.majorTickMark = ax.minorTickMark = "none"
    ch.x_axis.spPr = GraphicalProperties(ln=LineProperties(solidFill=LINE, w=9525))
    ch.y_axis.spPr = no_line()
    ch.y_axis.majorGridlines = ChartLines(spPr=GraphicalProperties(ln=LineProperties(solidFill="ECEFF3", w=6350)))


def labels(series, fmt, color=INK, position="outEnd", size=9, bold=False):
    series.dLbls = DataLabelList()
    series.dLbls.showVal = True
    for attr in ("showSerName", "showCatName", "showLegendKey", "showPercent", "showLeaderLines"):
        setattr(series.dLbls, attr, False)
    series.dLbls.numFmt = fmt
    series.dLbls.position = position
    series.dLbls.txPr = rich(size, color, bold)


def hide_value_axis(ch):
    ch.y_axis.delete = True
    ch.y_axis.majorGridlines = None


def fill(series, color):
    series.graphicalProperties.solidFill = color
    series.graphicalProperties.line.noFill = True


def anchor(col_from, row_from, col_to, row_to):
    """Pin a chart exactly to a cell block (0-based column/row of the first cell and of the cell AFTER the last)."""
    # the narrow gutter columns / spacer rows between blocks give the white space between charts
    return TwoCellAnchor(_from=AnchorMarker(col=col_from, colOff=0, row=row_from, rowOff=0),
                         to=AnchorMarker(col=col_to, colOff=0, row=row_to, rowOff=0))


# ============================================================================= grid
# 6 groups × (3 content columns + 1 narrow gutter). Group g content = columns 2+4g .. 4+4g (1-based).
def gcol(g, k=0):
    return 2 + 4 * g + k


def gletter(g, k=0):
    return get_column_letter(gcol(g, k))


def span(g1, g2):                                  # e.g. "B" .. "D" of group g1..g2 for merges
    return gletter(g1), gletter(g2, 2)


# ============================================================================= build
def build():
    sales, returns, targets = load()
    wb = openpyxl.load_workbook(WORKBOOK if WORKBOOK.exists() else TEMPLATE)
    for name in ["Dashboard", "Calc", "Sales", "Returns", "Targets", "Lists", "Targets_Long"]:
        if name in wb.sheetnames:
            del wb[name]

    d = wb.create_sheet("Dashboard", 1)
    c = wb.create_sheet("Calc")
    S = write_table(wb, "Sales", sales, "Source: vw_sales_lines + helper columns · refresh: export_views.py → build_dashboard.py", 3)
    R = write_table(wb, "Returns", returns, "Source: vw_returns_detail (MySQL)", 4)
    T = write_table(wb, "Targets", targets, "Source: vw_region_month_target – Finance targets unpivoted, ₹ lakh → ₹", 5)

    cats = sales[sales["counts_as_sale"] == 1].groupby("category")["net_amount"].sum().sort_values(ascending=False).index.tolist()
    li = wb.create_sheet("Lists")
    lists = {"Region": ["All"] + REGIONS, "Month": ["All"] + MONTHS, "Channel": ["All"] + CHANNELS,
             "Category": ["All"] + sorted(cats)}
    for j, (k, vals) in enumerate(lists.items(), 1):
        for i, v in enumerate([k] + vals, 1):
            li.cell(i, j, v)
    li.sheet_state = "hidden"

    # ------------------------------------------------------------------ sheet canvas
    d.sheet_view.showGridLines = False
    d.sheet_view.zoomScale = 80          # whole dashboard width fits a laptop screen
    d.sheet_properties.tabColor = NAVY
    d.column_dimensions["A"].width = 2
    for g in range(6):
        for k in range(3):
            d.column_dimensions[gletter(g, k)].width = 9.5
        d.column_dimensions[get_column_letter(gcol(g, 3))].width = 1.7
    heights = {1: 8, 2: 34, 3: 20, 4: 10, 5: 14, 6: 24, 7: 12, 8: 18, 9: 38, 10: 18, 11: 12, 30: 12, 49: 12,
               50: 20, 51: 20, 52: 20, 53: 20, 54: 10, 55: 16}
    for r in range(1, 57):
        d.row_dimensions[r].height = heights.get(r, 15)
    bg = PatternFill("solid", fgColor=BG)
    for row in d.iter_rows(min_row=1, max_row=56, min_col=1, max_col=gcol(5, 3) + 1):
        for cell in row:
            cell.fill = bg
            cell.font = Font(name=FONT, color=INK)

    def box(rng, color=CARD, accent=None, accent_side="left"):
        first, last = rng.split(":")
        cells = d[rng]
        thin, edge = Side(style="thin", color=LINE), Side(style="thick", color=accent) if accent else None
        for r_i, row in enumerate(cells):
            for c_i, cell in enumerate(row):
                cell.fill = PatternFill("solid", fgColor=color)
                cell.border = Border(
                    left=(edge if accent and accent_side == "left" else thin) if c_i == 0 else None,
                    right=thin if c_i == len(row) - 1 else None,
                    top=(edge if accent and accent_side == "top" else thin) if r_i == 0 else None,
                    bottom=thin if r_i == len(cells) - 1 else None)

    # ------------------------------------------------------------------ header
    hdr = PatternFill("solid", fgColor=NAVY)
    for row in d[f"B2:{gletter(5, 2)}3"]:
        for cell in row:
            cell.fill = hdr
    d.merge_cells(f"B2:{gletter(3, 2)}2")
    d["B2"] = "KartNova Retail  ·  FY 2025-26 Performance Dashboard"
    d["B2"].font = Font(name=FONT, size=20, bold=True, color="FFFFFF")
    d["B2"].alignment = Alignment(vertical="center", indent=1)
    d.merge_cells(f"B3:{gletter(3, 2)}3")
    d["B3"].font = Font(name=FONT, size=10, color="C9D6E8")
    d["B3"].alignment = Alignment(vertical="top", indent=1)
    d.merge_cells(f"{gletter(4)}2:{gletter(5, 2)}3")
    d[f"{gletter(4)}2"] = "1 Apr 2025 – 31 Mar 2026\nNet sales excl. cancelled & RTO · Source: MySQL views"
    d[f"{gletter(4)}2"].font = Font(name=FONT, size=9, color="C9D6E8")
    d[f"{gletter(4)}2"].alignment = Alignment(horizontal="right", vertical="center", wrap_text=True, indent=1)

    # ------------------------------------------------------------------ filters
    fcell = {}
    for g, name in enumerate(["Region", "Month", "Channel", "Category"]):
        a, b = span(g, g)
        d[f"{a}5"] = name.upper()
        d[f"{a}5"].font = Font(name=FONT, size=8, bold=True, color=MUTED)
        d.merge_cells(f"{a}6:{b}6")
        cell = d[f"{a}6"]
        cell.value = "All"
        cell.font = Font(name=FONT, size=11, bold=True, color=NAVY)
        cell.alignment = Alignment(vertical="center", indent=1)
        box(f"{a}6:{b}6", CARD, TEAL)
        col = get_column_letter(g + 1)
        dv = DataValidation(type="list", formula1=f"=Lists!${col}$2:${col}${len(lists[name]) + 1}", allow_blank=False,
                            showErrorMessage=True, errorTitle="Pick from the list", error="Choose a value from the list (or All).")
        d.add_data_validation(dv)
        dv.add(cell)
        fcell[name] = f"Dashboard!${a}$6"
    a, b = span(4, 5)
    d.merge_cells(f"{a}5:{b}6")
    d[f"{a}5"] = ("▾ Pick a value in any filter – KPIs, charts and chart titles update. 'All' clears it.\n"
                  "Target figures use the Region and Month filters (Finance sets no channel/category targets).")
    d[f"{a}5"].font = Font(name=FONT, size=8, italic=True, color=MUTED)
    d[f"{a}5"].alignment = Alignment(wrap_text=True, vertical="center")
    d["B3"] = (f'="Showing:  "&IF({fcell["Region"]}="All","All regions",{fcell["Region"]})&"  ·  "'
               f'&IF({fcell["Month"]}="All","Apr-25 – Mar-26",{fcell["Month"]})&"  ·  "'
               f'&IF({fcell["Channel"]}="All","All channels",{fcell["Channel"]})&"  ·  "'
               f'&IF({fcell["Category"]}="All","All categories",{fcell["Category"]})')

    # ------------------------------------------------------------------ Calc: criteria + KPI inputs
    c.sheet_properties.tabColor = SOFT[1]
    c["A1"] = "Calculation sheet – SUMIFS driven by the Dashboard filters. Do not type here."
    c["A1"].font = Font(name=FONT, italic=True, color=MUTED)
    crit = {}
    for i, name in enumerate(["Region", "Month", "Channel", "Category"], 3):
        c.cell(i, 1, f"crit_{name.lower()}")
        c.cell(i, 2, f'=IF({fcell[name]}="All","*",{fcell[name]})')
        crit[name] = f"Calc!$B${i}"
    cr, cm, cc, ck = crit["Region"], crit["Month"], crit["Channel"], crit["Category"]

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

    kpi_defs = {
        "net_sales": sales_f("net_amount"),
        "orders": f'IF({fcell["Category"]}="All",{sales_f("order_w")},{sales_f("order_cat_w")})',
        "units": sales_f("quantity"),
        "margin_num": sales_f("gross_margin", [(S["has_cost"], 1)]),
        "margin_den": sales_f("net_amount", [(S["has_cost"], 1)]),
        "returned": sales_f("returned_online", counted=False),
        "delivered": sales_f("delivered_online", counted=False),
        "refunds": refund_f(),
        "target": target_f(),
        "sales_rm": sales_f("net_amount", channel=q("*"), cat=q("*")),
        "refunds_rm": refund_f(channel=q("*"), cat=q("*")),
    }
    c["D2"] = "KPI inputs"
    c["D2"].font = Font(name=FONT, bold=True)
    K = {}
    for i, (k, f) in enumerate(kpi_defs.items(), 3):
        c.cell(i, 4, k)
        c.cell(i, 5, "=" + f)
        K[k] = f"Calc!$E${i}"

    # ------------------------------------------------------------------ KPI cards
    cards = [
        ("NET SALES", f"={K['net_sales']}/100000", '"₹"#,##0.0" L"', NAVY,
         f'="After refunds  ₹"&TEXT(({K["net_sales"]}-{K["refunds"]})/100000,"#,##0.0")&" L"'),
        ("ORDERS", f"=ROUND({K['orders']},0)", "#,##0", TEAL,
         f'=TEXT({K["units"]},"#,##0")&" units sold"'),
        ("AVERAGE ORDER VALUE", f"=IFERROR({K['net_sales']}/{K['orders']},0)", '"₹"#,##0', NAVY,
         '="Net sales per order"'),
        ("GROSS MARGIN", f"=IFERROR({K['margin_num']}/{K['margin_den']},0)", "0.0%", TEAL,
         f'="₹"&TEXT({K["margin_num"]}/100000,"#,##0.0")&" L gross profit"'),
        ("RETURN RATE", f'=IFERROR({K["returned"]}/{K["delivered"]},0)', "0.0%", ORANGE,
         f'=TEXT({K["returned"]},"#,##0")&" of "&TEXT({K["delivered"]},"#,##0")&" online lines"'),
        ("TARGET ACHIEVEMENT", f'=IFERROR(({K["sales_rm"]}-{K["refunds_rm"]})/{K["target"]},0)', "0.0%", GREEN,
         f'="₹"&TEXT(({K["sales_rm"]}-{K["refunds_rm"]})/100000,"#,##0.0")&" L vs ₹"&TEXT({K["target"]}/100000,"#,##0.0")&" L target"'),
    ]
    for g, (label, formula, fmt, accent, context) in enumerate(cards):
        a, b = span(g, g)
        box(f"{a}8:{b}10", CARD, accent)
        for r, val, font, fmt_ in [(8, label, Font(name=FONT, size=8, bold=True, color=MUTED), None),
                                   (9, formula, Font(name=FONT, size=24, bold=True, color=INK), fmt),
                                   (10, context, Font(name=FONT, size=9, color=MUTED), None)]:
            d.merge_cells(f"{a}{r}:{b}{r}")
            cell = d[f"{a}{r}"]
            cell.value, cell.font = val, font
            cell.alignment = Alignment(vertical="center", indent=1)
            if fmt_:
                cell.number_format = fmt_
    tgt = f"{gletter(5)}9"
    d.conditional_formatting.add(tgt, CellIsRule(operator="lessThan", formula=["1"], font=Font(color=RED, bold=True)))
    d.conditional_formatting.add(tgt, CellIsRule(operator="greaterThanOrEqual", formula=["1"], font=Font(color=GREEN, bold=True)))

    # ------------------------------------------------------------------ Calc: chart tables + dynamic titles
    row = 18

    def table(title, header, rows):
        nonlocal row
        c.cell(row, 1, title).font = Font(name=FONT, bold=True, color=NAVY)
        for j, h in enumerate(header, 1):
            c.cell(row + 1, j, h).font = Font(name=FONT, bold=True)
        for i, r in enumerate(rows, row + 2):
            for j, v in enumerate(r, 1):
                c.cell(i, j, v)
        top, bottom = row + 1, row + 1 + len(rows)
        row += len(rows) + 4
        return top, bottom

    def rng(col, t):                          # absolute data range (no header) of a column in a Calc table
        L = get_column_letter(col)
        return f"Calc!${L}${t[0] + 1}:${L}${t[1]}"

    # 1 · monthly net sales after refunds vs target (trend: ignores the Month filter)
    t1 = table("1 · Monthly net sales after refunds vs target (₹ L) – ignores Month filter",
               ["Month", "Net sales after refunds", "Target"],
               [[m, f"=({sales_f('net_amount', month=q(m))}-{refund_f(month=q(m))})/100000",
                 f"={target_f(month=q(m))}/100000"] for m in MONTHS])
    # 2 · region actual vs target (Region + Month only, like Finance targets)
    t2 = table("2 · Region net sales after refunds vs target (₹ L) – Month filter only",
               ["Label", "Target", "Actual", "Achievement", "Region"],
               [[f'=E{{r}}&"  ·  "&TEXT(D{{r}},"0%")',
                 f"={target_f(region=q(g))}/100000",
                 f"=({sales_f('net_amount', region=q(g), channel=q('*'), cat=q('*'))}-{refund_f(region=q(g), channel=q('*'), cat=q('*'))})/100000",
                 "=IFERROR(C{r}/B{r},0)", g] for g in REGIONS])
    # 3 · channel share of net sales per fiscal quarter
    t3_raw = table("3a · Channel net sales by fiscal quarter (₹ L)", ["Quarter"] + CHANNELS,
                   [[qq] + [f"={sales_f('net_amount', [(S['fiscal_quarter'], q(qq))], channel=q(ch))}/100000"
                            for ch in CHANNELS] for qq in QUARTERS])
    t3 = table("3b · Channel share of net sales by quarter", ["Quarter"] + CHANNELS,
               [[qq] + [f"=IFERROR({get_column_letter(j)}{t3_raw[0] + 1 + i}/SUM($B${t3_raw[0] + 1 + i}:$D${t3_raw[0] + 1 + i}),0)"
                        for j in range(2, 5)] for i, qq in enumerate(QUARTERS)])
    # 4 · category net sales + gross margin (₹ L), label carries margin %
    t4 = table("4 · Category net sales and gross margin (₹ L)", ["Label", "Net sales", "Gross margin", "Margin %", "Category"],
               [[f'=E{{r}}&"  ·  "&TEXT(D{{r}},"0%")&" margin"',
                 f"={sales_f('net_amount', cat=q(k))}/100000",
                 f"={sales_f('gross_margin', [(S['has_cost'], 1)], cat=q(k))}/100000",
                 f"=IFERROR({sales_f('gross_margin', [(S['has_cost'], 1)], cat=q(k))}/{sales_f('net_amount', [(S['has_cost'], 1)], cat=q(k))},0)",
                 k] for k in cats])
    # 5 · share of each warehouse's returns by reason
    t5_raw = table("5a · Returns by warehouse and reason (count)", ["Warehouse"] + REASONS,
                   [[w] + [f"=COUNTIFS({R['warehouse']},{q(w)},{R['return_reason']},{q(rs)},{R['region']},{cr},"
                           f"{R['order_month_label']},{cm},{R['channel']},{cc},{R['category']},{ck})" for rs in REASONS]
                    for w, _ in WAREHOUSES])
    first, last = t5_raw[0] + 1, t5_raw[1]
    t5 = table("5b · Share of each warehouse's returns", ["Warehouse"] + REASONS,
               [[f"{w}  ·  {reg}"] + [f"=IFERROR({get_column_letter(j)}{first + i}/SUM($B${first + i}:$G${first + i}),0)"
                                     for j in range(2, 8)] for i, (w, reg) in enumerate(WAREHOUSES)])

    # chart data labels are source-linked, so the Calc cells carry the display formats
    def fmt(t, cols, number_format):
        for r_ in range(t[0] + 1, t[1] + 1):
            for col in cols:
                c.cell(r_, col).number_format = number_format
    fmt(t1, [2, 3], "0.0")
    fmt(t2, [2, 3], '"₹"0.0" L"')
    fmt(t2, [4], "0%")
    fmt(t3_raw, [2, 3, 4], "0.0")
    fmt(t3, [2, 3, 4], "0%")
    fmt(t4, [2], '"₹"0" L"')
    fmt(t4, [3], '"₹"0.0" L"')
    fmt(t4, [4], "0%")
    fmt(t5, range(2, 8), "0%")

    # replace the {r} placeholders with the actual row numbers
    for t in (t2, t4):
        for r_ in range(t[0] + 1, t[1] + 1):
            for col in range(1, 6):
                v = c.cell(r_, col).value
                if isinstance(v, str) and "{r}" in v:
                    c.cell(r_, col).value = v.replace("{r}", str(r_))

    # dynamic chart titles (restate the insight for the current filter)
    m_val, m_lab = rng(2, t1), rng(1, t1)
    a_val, reg_lab = rng(4, t2), rng(5, t2)
    k_net, k_pct, k_lab = rng(2, t4), rng(4, t4), rng(5, t4)
    titles = {
        "t1": f'=IFERROR("Peak month: "&INDEX({m_lab},MATCH(MAX({m_val}),{m_val},0))&" at ₹"&TEXT(MAX({m_val}),"0.0")'
              f'&" L after refunds – "&TEXT(MAX({m_val})/AVERAGE({m_val}),"0.00")&"× an average month","Monthly net sales vs target")',
        "t2": f'=IFERROR("Target: "&INDEX({reg_lab},MATCH(MIN({a_val}),{a_val},0))&" lowest at "&TEXT(MIN({a_val}),"0%")'
              f'&", "&INDEX({reg_lab},MATCH(MAX({a_val}),{a_val},0))&" highest at "&TEXT(MAX({a_val}),"0%"),"Net sales vs target")',
        "t3": f'=IFERROR("App share of sales: "&TEXT(C{t3[0] + 1},"0%")&" in Q1 → "&TEXT(C{t3[1]},"0%")&" in Q4","Channel mix")',
        "t4": f'=IFERROR("Best margin: "&INDEX({k_lab},MATCH(_xlfn.MAXIFS({k_pct},{k_net},">0"),{k_pct},0))&" "'
              f'&TEXT(_xlfn.MAXIFS({k_pct},{k_net},">0"),"0%")&"  ·  lowest: "&INDEX({k_lab},MATCH(_xlfn.MINIFS({k_pct},{k_net},">0"),{k_pct},0))'
              f'&" "&TEXT(_xlfn.MINIFS({k_pct},{k_net},">0"),"0%"),"Category sales and margin")',
        # all regions: East (WH-KOL) vs the rest · one region filtered: that region's damage share
        "t5": f'=IFERROR(IF({fcell["Region"]}="All","Damaged in transit: "&TEXT(B{t5[0] + 3},"0%")&" of WH-KOL returns vs "'
              f'&TEXT((B{first}+B{first + 1}+B{first + 3})/(SUM(B{first}:G{first + 1})+SUM(B{first + 3}:G{first + 3})),"0%")'
              f'&" elsewhere","Damaged in transit: "&TEXT(SUM(B{first}:B{last})/SUM(B{first}:G{last}),"0%")&" of "'
              f'&{fcell["Region"]}&" returns"),"Return reasons by warehouse")',
    }
    c["G2"] = "Dynamic chart titles"
    c["G2"].font = Font(name=FONT, bold=True)
    T_REF = {}
    for i, (k, f) in enumerate(titles.items(), 3):
        c.cell(i, 7, f)
        T_REF[k] = f"'Calc'!$G${i}"
    c.column_dimensions["A"].width = 34
    for col in "BCDEFG":
        c.column_dimensions[col].width = 16

    # ------------------------------------------------------------------ charts
    def ref(col, t, header=True):
        return Reference(c, min_col=col, min_row=t[0] if header else t[0] + 1, max_row=t[1])

    # Chart 1: monthly columns + dashed target line
    ch1 = BarChart()
    ch1.add_data(ref(2, t1), titles_from_data=True)
    ch1.set_categories(ref(1, t1, header=False))
    ch1.gapWidth = 45
    fill(ch1.series[0], NAVY)
    ln1 = LineChart()
    ln1.add_data(ref(3, t1), titles_from_data=True)
    s = ln1.series[0]
    s.smooth = False
    s.graphicalProperties.line.solidFill = ORANGE
    s.graphicalProperties.line.width = 28575
    s.graphicalProperties.line.prstDash = "dash"
    s.marker.symbol = "none"
    style_chart(ch1, T_REF["t1"])
    ch1.y_axis.number_format = "#,##0"
    ln1.x_axis, ln1.y_axis = ch1.x_axis, ch1.y_axis   # share the styled axes (else the line's defaults win)
    ch1 += ln1

    # Chart 2: region target (light) vs actual (teal) with ₹ labels; label carries achievement %
    ch2 = BarChart()
    ch2.add_data(ref(2, t2), titles_from_data=True)
    ch2.add_data(ref(3, t2), titles_from_data=True)
    ch2.set_categories(ref(1, t2, header=False))
    ch2.gapWidth, ch2.overlap = 60, -10
    fill(ch2.series[0], SOFT[2])
    fill(ch2.series[1], TEAL)
    labels(ch2.series[0], '"₹"0.0" L"', MUTED)       # target value in grey above the target bar
    labels(ch2.series[1], '"₹"0.0" L"', INK, bold=True)
    style_chart(ch2, T_REF["t2"])
    hide_value_axis(ch2)

    # Chart 3: channel share, stacked to 100 %, white % labels
    ch3 = BarChart()
    ch3.grouping, ch3.overlap, ch3.gapWidth = "stacked", 100, 55
    for j in range(2, 5):
        ch3.add_data(ref(j, t3), titles_from_data=True)
    ch3.set_categories(ref(1, t3, header=False))
    for s_, colr in zip(ch3.series, [NAVY, TEAL, SOFT[0]]):
        fill(s_, colr)
        labels(s_, "0%", "FFFFFF", "ctr", 9, True)
    style_chart(ch3, T_REF["t3"])
    hide_value_axis(ch3)
    ch3.y_axis.scaling.min, ch3.y_axis.scaling.max = 0, 1

    # Chart 4: horizontal bars – net sales (light) with gross margin (teal) inside; label = category · margin %
    ch4 = BarChart()
    ch4.type, ch4.overlap, ch4.gapWidth = "bar", 100, 45
    ch4.add_data(ref(2, t4), titles_from_data=True)
    ch4.add_data(ref(3, t4), titles_from_data=True)
    ch4.set_categories(ref(1, t4, header=False))
    fill(ch4.series[0], SOFT[2])
    fill(ch4.series[1], TEAL)
    labels(ch4.series[0], '"₹"0" L"', MUTED, "outEnd", 8)
    style_chart(ch4, T_REF["t4"])
    ch4.x_axis.scaling.orientation = "maxMin"          # biggest category at the top
    hide_value_axis(ch4)

    # Chart 5: 100 % horizontal bars per warehouse – damage in red, other reasons muted
    ch5 = BarChart()
    ch5.type, ch5.grouping, ch5.overlap, ch5.gapWidth = "bar", "stacked", 100, 45
    for j in range(2, 8):
        ch5.add_data(ref(j, t5), titles_from_data=True)
    ch5.set_categories(ref(1, t5, header=False))
    for s_, colr in zip(ch5.series, [RED, NAVY, SOFT[3], SOFT[0], SOFT[1], SOFT[2]]):
        fill(s_, colr)
    labels(ch5.series[0], "0%", "FFFFFF", "ctr", 9, True)
    labels(ch5.series[1], "0%", "FFFFFF", "ctr", 9, False)
    style_chart(ch5, T_REF["t5"])
    ch5.x_axis.scaling.orientation = "maxMin"
    hide_value_axis(ch5)
    ch5.y_axis.scaling.min, ch5.y_axis.scaling.max = 0, 1

    # place on the grid: rows 12-29 (0-based 11..29) and 31-48 (0-based 30..48)
    col0 = lambda g: gcol(g) - 1            # 0-based first content column of group g
    end = lambda g: gcol(g, 3) - 1          # 0-based gutter column after group g
    for ch, g1, g2, r1, r2 in [(ch1, 0, 3, 11, 29), (ch2, 4, 5, 11, 29),
                               (ch3, 0, 1, 30, 48), (ch4, 2, 3, 30, 48), (ch5, 4, 5, 30, 48)]:
        d.add_chart(ch, anchor(col0(g1), r1, end(g2), r2))

    # ------------------------------------------------------------------ key insights + footer
    d["B50"] = "KEY INSIGHTS  ·  FULL YEAR"
    d["B50"].font = Font(name=FONT, size=9, bold=True, color=MUTED)
    insights = [
        (NAVY, "99.1% of target – North is the gap. ",
         "₹438.4 L after refunds vs ₹442.2 L. North missed all 12 months (90%); East beat every month (108%)."),
        (TEAL, "Fashion makes the money. ",
         "22% of sales but 46% of gross profit. Electronics is 40% of sales at a 4% margin and loses money above 10% discount."),
        (RED, "Fix the East's last mile. ",
         "3.6× the transit damage and 2 extra delivery days with the same product mix – plus the highest COD use."),
    ]
    for i, (accent, head, body) in enumerate(insights):
        a, b = span(2 * i, 2 * i + 1)
        box(f"{a}51:{b}53", CARD, accent, "top")
        d.merge_cells(f"{a}51:{b}53")
        cell = d[f"{a}51"]
        cell.value = CellRichText(TextBlock(InlineFont(rFont=FONT, sz=11, b=True, color=accent), head),
                                  TextBlock(InlineFont(rFont=FONT, sz=10, color=INK), body))
        cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
    d.merge_cells(f"B55:{gletter(5, 2)}55")
    d["B55"] = ("Definitions: net sales = qty × price × (1 − discount), excl. Cancelled & RTO · margin on lines with a known cost · "
                "return rate = returned ÷ delivered online lines · target = (net sales − refunds) ÷ Finance target.   "
                "Source: MySQL kartnova views → python/build_dashboard.py · KartNova Retail is fictional; data is synthetic.")
    d["B55"].font = Font(name=FONT, size=8, italic=True, color=MUTED)
    d["B55"].alignment = Alignment(wrap_text=True, vertical="top")
    d.row_dimensions[55].height = 26

    d.print_area = f"A1:{get_column_letter(gcol(5, 3))}56"
    d.page_setup.orientation = "landscape"
    d.page_setup.fitToWidth = 1
    d.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)

    wb.calculation.fullCalcOnLoad = True
    order = ["Start_Here", "Dashboard", "Sales", "Returns", "Targets", "Calc", "Profiling_Day1", "Lists"]
    wb._sheets = [wb[n] for n in order if n in wb.sheetnames]
    wb.active = wb.sheetnames.index("Dashboard")
    for ws in wb.worksheets:
        ws.sheet_view.tabSelected = ws.title == "Dashboard"
    wb.save(OUTPUT)
    print(f"Saved {OUTPUT}: Sales {len(sales):,} rows, Returns {len(returns):,}, Targets {len(targets)}")


if __name__ == "__main__":
    build()
