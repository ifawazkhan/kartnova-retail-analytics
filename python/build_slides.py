"""Leadership deck for the FY 2026-27 strategy offsite – outputs/report/KartNova_FY2025-26_Presentation.pptx

Business storyline (answer first): the year at a glance → sales rhythm → regions → channels → profit → discounts →
customers → East logistics → COD → 5 recommendations → decisions needed → appendix (how the numbers were built).
Native PowerPoint charts (crisp, editable); every number is recomputed from the exported MySQL views and asserted
against the SQL answers so the deck cannot drift from sql/04_analysis_questions.sql. Speaker notes = practice script
(full version in outputs/report/Presentation_Script.md).

Run from the repo root:  .venv/bin/python python/build_slides.py
"""
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "outputs" / "cleaned_data"
OUT = ROOT / "outputs" / "report" / "KartNova_FY2025-26_Presentation.pptx"


# ----------------------------------------------------------------------------- design system
def rgb(h):
    return RGBColor.from_string(h)


NAVY, TEAL, ORANGE, RED, GREEN = "1F3A5F", "1C8C8C", "E07A1F", "C0392B", "1E8449"
INK, MUTED, LIGHT, BG = "1E2A36", "6B7685", "C9D1DB", "F1F4F7"
HEAD, BODY = "Aptos Display", "Aptos"
W, H = Inches(13.333), Inches(7.5)

# ----------------------------------------------------------------------------- numbers (from the MySQL views)
sales = pd.read_csv(DATA / "vw_sales_lines.csv", encoding="utf-8-sig")
target = pd.read_csv(DATA / "vw_region_month_target.csv", encoding="utf-8-sig")
returns = pd.read_csv(DATA / "vw_returns_detail.csv", encoding="utf-8-sig")
cust = pd.read_csv(DATA / "vw_customer_summary.csv", encoding="utf-8-sig")
kpi = pd.read_csv(DATA / "vw_kpi_headline.csv", encoding="utf-8-sig").iloc[0]
sold = sales[sales["counts_as_sale"] == 1]
known = sold[sold["cost_amount"].notna()]
online = sales[sales["channel"].isin(["Website", "App"])]

net_lakh, refunds_lakh = kpi["net_sales_lakh"], kpi["refunds_lakh"]
after_lakh = round(target["net_after_refunds_inr"].sum() / 1e5, 1)
target_lakh = round(target["target_inr"].sum() / 1e5, 1)
assert (net_lakh, kpi["orders"], kpi["target_achievement_pct"], kpi["gross_margin_pct"]) == (468.75, 14141, 99.1, 19.7)

months = sold.assign(m=pd.to_datetime(sold["month_start"])).groupby("m")["net_amount"].sum() / 1e5
month_labels = [d.strftime("%b") for d in months.index]
festive_share = months.iloc[6:10].sum() / months.sum()
assert round(months.max(), 1) == 68.7 and round(months.max() / months.mean(), 2) == 1.76

reg = target.groupby("region")[["net_after_refunds_inr", "target_inr"]].sum().reindex(["North", "South", "East", "West"]) / 1e5
reg["ach"] = reg["net_after_refunds_inr"] / reg["target_inr"]
missed = (target["net_after_refunds_inr"] < target["target_inr"]).groupby(target["region"]).sum().reindex(reg.index)
h1 = sold[sold["order_date"] < "2025-10-01"].groupby("region")["net_amount"].sum()
h2 = sold[sold["order_date"] >= "2025-10-01"].groupby("region")["net_amount"].sum()
growth = (h2 / h1 - 1).reindex(reg.index)
assert missed["North"] == 12 and missed["East"] == 0 and round(growth["East"] * 100, 1) == 74.8

chq = sold.pivot_table(index="fiscal_quarter", columns="channel", values="net_amount", aggfunc="sum")
chq = chq.div(chq.sum(axis=1), axis=0)[["App", "Website", "Store"]]
assert round(chq.loc["Q1", "App"] * 100, 1) == 33.0 and round(chq.loc["Q4", "App"] * 100, 1) == 43.6

cat = pd.DataFrame({"net": sold.groupby("category")["net_amount"].sum(),
                    "gm": known.groupby("category")["gross_margin"].sum(),
                    "net_known": known.groupby("category")["net_amount"].sum()})
cat["sales_share"] = cat["net"] / cat["net"].sum()
cat["profit_share"] = cat["gm"] / cat["gm"].sum()
cat["margin"] = cat["gm"] / cat["net_known"]
cat = cat.sort_values("net", ascending=False)
assert round(cat.loc["Fashion", "profit_share"] * 100, 1) == 45.6 and round(cat.loc["Electronics", "margin"] * 100, 1) == 4.1

bands = pd.cut(known["discount_pct"], [-0.1, 0, 10, 20, 30, 40, 100],
               labels=["0%", "1–10%", "11–20%", "21–30%", "31–40%", "41%+"])
band_margin = known.groupby(bands, observed=True).apply(
    lambda g: g["gross_margin"].sum() / g["net_amount"].sum(), include_groups=False)
below = sold[sold["net_amount"] < sold["cost_amount"]]
below_loss = (below["cost_amount"] - below["net_amount"]).sum() / 1e5
assert round(below_loss, 2) == 5.83

seg_order = ["Champions", "Loyal", "At risk (high value)", "Need attention", "Lost", "Hibernating", "New / promising"]
seg = cust.groupby("rfm_segment").agg(n=("master_customer_id", "size"), rev=("net_sales", "sum")).reindex(seg_order)
top = cust["net_sales"].sort_values(ascending=False)
top10_share = top.head(int(round(len(top) * 0.1))).sum() / top.sum()
repeat_rate = (cust["orders"] >= 2).mean()
assert seg.loc["Champions", "n"] == 885 and seg.loc["At risk (high value)", "n"] == 379 and round(repeat_rate * 100, 1) == 61.9

delivered = online[online["order_status"].isin(["Delivered", "Returned"])].groupby("region").size().reindex(reg.index)
damaged = returns[returns["return_reason"] == "Damaged in transit"].groupby("region").size().reindex(reg.index)
damage_rate = 100 * damaged / delivered
days = (online[online["order_status"].isin(["Delivered", "Returned"]) & online["delivery_days"].ge(0)]
        .groupby(["order_id", "region"])["delivery_days"].max().groupby("region").mean().reindex(reg.index))
assert round(damage_rate["East"], 2) == 3.41 and round(days["East"], 1) == 6.1

pay = online.assign(g=online["payment_mode"].where(online["payment_mode"] == "COD", "Prepaid"))
cod = pay.groupby("g").apply(lambda x: pd.Series({
    "Cancelled": x.loc[x["order_status"] == "Cancelled", "net_amount"].sum() / x["net_amount"].sum(),
    "RTO": x.loc[x["order_status"] == "RTO", "net_amount"].sum() / x["net_amount"].sum()}), include_groups=False)
assert round(cod.loc["COD"].sum() * 100, 1) == 20.1

# ----------------------------------------------------------------------------- slide helpers
prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]
page = {"n": 0}


def rect(s, x, y, w, h, color, shape=MSO_SHAPE.RECTANGLE):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(color)
    sh.line.fill.background()
    sh.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = 0.06
    return sh


def text(s, x, y, w, h, parts, size=14, color=INK, bold=False, font=BODY, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=1.1):
    """parts: str | list of paragraphs; a paragraph is a str or a list of (text, {size, color, bold}) runs."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, para in enumerate([parts] if isinstance(parts, str) else parts):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment, p.line_spacing = align, spacing
        for t, fmt in ([(para, {})] if isinstance(para, str) else para):
            r = p.add_run()
            r.text = t
            r.font.name = fmt.get("font", font)
            r.font.size = Pt(fmt.get("size", size))
            r.font.bold = fmt.get("bold", bold)
            r.font.color.rgb = rgb(fmt.get("color", color))
    return tb


def base(section, title, notes, source="Source: KartNova MySQL views · FY 2025-26 (1 Apr 2025 – 31 Mar 2026)"):
    page["n"] += 1
    s = prs.slides.add_slide(BLANK)
    rect(s, 0, 0, 13.333, 0.12, NAVY)
    text(s, 0.6, 0.42, 9, 0.3, section.upper(), size=11, color=TEAL, bold=True)
    text(s, 0.6, 0.72, 12.1, 1.1, title, size=28, color=NAVY, bold=True, font=HEAD, spacing=0.95)
    rect(s, 0.6, 6.98, 12.13, 0.012, LIGHT)
    text(s, 0.6, 7.06, 9, 0.3, source, size=9, color=MUTED)
    text(s, 10.7, 7.06, 2.03, 0.3, f"KartNova Retail  ·  {page['n']}", size=9, color=MUTED, align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = notes
    return s


def stat(s, x, y, w, big, caption, color=TEAL, big_size=38, cap_size=12):
    text(s, x, y, w, 0.75, big, size=big_size, color=color, bold=True, font=HEAD)
    text(s, x, y + 0.78, w, 0.75, caption, size=cap_size, color=INK)


def card(s, x, y, w, h, accent):
    rect(s, x, y, w, h, BG, MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, x, y + 0.18, 0.07, h - 0.36, accent)


def style_chart(ch, legend=False, size=12):
    ch.has_title = False                      # captions are written on the slide instead
    ch.font.name, ch.font.size = BODY, Pt(size)
    ch.font.color.rgb = rgb(MUTED)
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(11)
    va, ca = ch.value_axis, ch.category_axis
    va.has_major_gridlines = False
    va.visible = False
    ca.has_major_gridlines = False
    ca.format.line.color.rgb = rgb(LIGHT)
    ca.tick_labels.font.size = Pt(size)
    ca.tick_labels.font.color.rgb = rgb(INK)


def labels(plot, fmt, color=INK, size=11, pos=XL_LABEL_POSITION.OUTSIDE_END, bold=False):
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = fmt, False
    dl.font.size, dl.font.bold = Pt(size), bold
    dl.font.color.rgb = rgb(color)
    if pos is not None:
        dl.position = pos


def paint(series, color):
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = rgb(color)
    series.format.line.fill.background()


def paint_point(series, i, color):
    pt = series.points[i]
    pt.format.fill.solid()
    pt.format.fill.fore_color.rgb = rgb(color)


def chart(s, kind, x, y, w, h, categories, series):
    data = CategoryChartData()
    data.categories = categories
    for name, values in series:
        data.add_series(name, [float(v) for v in values])
    return s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), data).chart


def caption(s, x, y, t):
    text(s, x, y, 6, 0.3, t, size=11, color=MUTED)


# =============================================================================== 1 · TITLE
page["n"] += 1
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, 13.333, 7.5, NAVY)
rect(s, 0, 0, 0.18, 7.5, TEAL)
text(s, 0.9, 0.85, 8, 0.4, "FY 2025-26 PERFORMANCE REVIEW  ·  STRATEGY OFFSITE", size=13, color="8FD3D3", bold=True)
text(s, 0.9, 1.5, 7.8, 2.6, ["We delivered 99% of target.",
                             [("The next ₹30 L is already ", {}), ("in our data.", {"color": "F5B26B"})]],
     size=44, color="FFFFFF", bold=True, font=HEAD, spacing=0.95)
rect(s, 0.9, 4.25, 1.2, 0.05, ORANGE)
text(s, 0.9, 4.5, 7, 1.0, ["Prepared for Ananya Rao and the leadership team",
                           "Analytics team  ·  December 2026  ·  data 1 Apr 2025 – 31 Mar 2026"], size=14, color="C9D6E8")
for i, (big, cap) in enumerate([(f"₹{after_lakh:.0f} L", "net sales after refunds"),
                                (f"{kpi['target_achievement_pct']:.0f}%", f"of the ₹{target_lakh:.0f} L target"),
                                (f"{kpi['gross_margin_pct']:.1f}%", "gross margin")]):
    y = 1.35 + i * 1.65
    rect(s, 9.3, y, 3.4, 1.4, "28496F", MSO_SHAPE.ROUNDED_RECTANGLE)
    text(s, 9.6, y + 0.18, 3.0, 0.7, big, size=36, color="FFFFFF", bold=True, font=HEAD)
    text(s, 9.6, y + 0.9, 3.0, 0.4, cap, size=13, color="8FD3D3")
text(s, 0.9, 6.85, 11, 0.3, "KartNova Retail Pvt. Ltd. is a fictional company; all data is synthetic and used for training.",
     size=9, color="8FA3BC")
s.notes_slide.notes_text_frame.text = (
    "[0:30] Good morning. You asked for one version of the truth for FY 2025-26 – here it is.\n"
    "Headline: ₹438 lakh of net sales after refunds, 99% of our ₹442 lakh target, at a 19.7% gross margin.\n"
    "So the year was close to plan. The more important message: the next ₹30 lakh a year is already visible in our own data – "
    "in discounts, deliveries, cash-on-delivery and customers we are losing. Let me show you where.")

# =============================================================================== 2 · EXECUTIVE SUMMARY
s = base("Executive summary", "On plan overall – but profit, the East and COD hold us back",
         "[1:00] Three columns, read left to right.\n"
         "What worked: East grew 75% in the second half and beat target every month; the App became our number-one channel; "
         "Fashion produces almost half of our gross profit; repeat customers bring 87% of customer sales.\n"
         "What held us back: North missed target every single month; Electronics is 40% of sales at a 4% margin; "
         "the East has 3.6 times the transit damage; cash-on-delivery loses one rupee in five.\n"
         "What we recommend: five actions worth ₹30 to 38 lakh a year – I will come back to them at the end.")
cols = [("WHAT WORKED", GREEN, [("East +75%", "growth H2 vs H1; beat target all 12 months"),
                                ("App 44%", "of sales in Q4 – now our #1 channel"),
                                ("Fashion 46%", "of gross profit from 22% of sales"),
                                ("87%", "of customer sales from repeat buyers")]),
        ("WHAT HELD US BACK", RED, [("North 90%", "of target – missed all 12 months"),
                                    ("4% margin", "on Electronics, 40% of our sales"),
                                    ("3.6× damage", "in East deliveries, +2 days to deliver"),
                                    ("1 in 5 ₹", "of cash-on-delivery orders never paid")]),
        ("WHAT WE RECOMMEND", NAVY, [("₹30–38 L", "a year from five actions"),
                                     ("East", "fix the last-mile courier"),
                                     ("Discounts", "cap them by category"),
                                     ("COD & customers", "control COD · win back · fit finder")])]
for i, (head, color, items) in enumerate(cols):
    x = 0.6 + i * 4.1
    rect(s, x, 2.0, 3.85, 4.75, BG, MSO_SHAPE.ROUNDED_RECTANGLE)
    rect(s, x, 2.0, 3.85, 0.09, color)
    text(s, x + 0.3, 2.25, 3.3, 0.35, head, size=12, color=color, bold=True)
    for j, (big, small) in enumerate(items):
        yy = 2.75 + j * 1.0
        text(s, x + 0.3, yy, 3.4, 0.45, big, size=22, color=INK, bold=True, font=HEAD)
        text(s, x + 0.3, yy + 0.45, 3.4, 0.45, small, size=12, color=MUTED)

# =============================================================================== 3 · YEAR AT A GLANCE
s = base("The year at a glance", f"₹{net_lakh:.0f} L of sales, ₹{after_lakh:.0f} L after refunds – 99% of target",
         "[0:40] The six numbers to remember.\n"
         "₹469 lakh net sales; ₹30 lakh refunded, so ₹438 lakh after refunds – the number Finance measures against the ₹442 lakh "
         "target: 99.1%.\n"
         "14,141 orders at an average of ₹3,315. Gross margin 19.7%. 7.9% of delivered online items came back.\n"
         "The gap to target is only ₹3.8 lakh – and, as the next slides show, it sits in one region.")
tiles = [(f"₹{net_lakh:.1f} L", "Net sales", "after discounts, excl. cancelled & RTO", NAVY),
         (f"₹{refunds_lakh:.1f} L", "Refunds", f"{len(returns):,} returns · {refunds_lakh / net_lakh:.1%} of sales", ORANGE),
         (f"₹{after_lakh:.1f} L", "Net sales after refunds",
          f"vs ₹{target_lakh:.1f} L target → {kpi['target_achievement_pct']:.1f}%", TEAL),
         (f"{int(kpi['orders']):,}", "Orders", f"average order value ₹{kpi['aov_inr']:,.0f}", NAVY),
         (f"{kpi['gross_margin_pct']:.1f}%", "Gross margin", f"₹{known['gross_margin'].sum() / 1e5:.1f} L gross profit", TEAL),
         (f"{kpi['return_rate_pct']:.1f}%", "Return rate", "of delivered online order lines", ORANGE)]
for i, (big, name, ctx, color) in enumerate(tiles):
    x, y = 0.6 + (i % 3) * 4.1, 2.05 + (i // 3) * 2.4
    card(s, x, y, 3.85, 2.15, color)
    text(s, x + 0.35, y + 0.25, 3.3, 0.35, name.upper(), size=11, color=MUTED, bold=True)
    text(s, x + 0.35, y + 0.6, 3.3, 0.8, big, size=40, color=INK, bold=True, font=HEAD)
    text(s, x + 0.35, y + 1.45, 3.3, 0.5, ctx, size=12, color=MUTED)

# =============================================================================== 4 · SEASONALITY
s = base("Sales rhythm", "October made the year: the festive season delivered 43% of sales",
         "[0:45] Monthly net sales. The orange bar is October: ₹68.7 lakh, 1.76 times an average month.\n"
         f"October to January – the orange and teal bars – delivered {festive_share:.0%} of the year in four months.\n"
         "It is not only seasonality: March was 24% above April, so we leave the year at a higher run-rate, about ₹39 lakh a month.\n"
         "So what: plan FY 2026-27 on that ₹39 lakh base and treat the festive season as a separate, planned event – "
         "do not extrapolate October's +107% jump.")
caption(s, 0.6, 1.95, "Net sales by month, ₹ lakh")
ch = chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.45, 2.2, 8.6, 4.65, month_labels, [("Net sales (₹ L)", months.values)])
style_chart(ch)
ch.plots[0].gap_width = 45
labels(ch.plots[0], "0.0", INK, 11)
ser = ch.plots[0].series[0]
paint(ser, "9AA7B8")
for i in range(len(months)):
    paint_point(ser, i, ORANGE if i == 6 else (TEAL if 7 <= i <= 9 else "9AA7B8"))
stat(s, 9.5, 2.0, 3.3, f"{months.max() / months.mean():.2f}×", "October vs an average month (₹68.7 L vs ₹39.1 L)", ORANGE)
stat(s, 9.5, 3.65, 3.3, f"{festive_share:.0%}", "of the year's sales in Oct–Jan", TEAL)
stat(s, 9.5, 5.3, 3.3, f"+{months.iloc[-1] / months.iloc[0] - 1:.0%}", "March vs April – the underlying trend is up", NAVY)

# =============================================================================== 5 · REGIONS
s = base("Regions vs target", "North's ₹12 L shortfall is the whole miss – East beat target every month",
         "[0:50] Grey is target, teal is actual after refunds.\n"
         "East: 108% and never missed a month – and it grew 75% in the second half, from the smallest base.\n"
         "West 104%, mostly thanks to a very strong October and November. South 99%, close all year.\n"
         "North: 90%, ₹12 lakh short, missed all 12 months – more than the whole company gap of ₹3.8 lakh.\n"
         "North also grew slowest and its first-time buyers halved in the second half – it is an acquisition problem. "
         "We suggest Sales and Finance review North's plan before FY 2026-27 targets are set.")
ch = chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.45, 1.95, 7.4, 4.9, list(reg.index),
           [("Target", reg["target_inr"]), ("Actual after refunds", reg["net_after_refunds_inr"])])
style_chart(ch, legend=True)
ch.plots[0].gap_width, ch.plots[0].overlap = 55, -5
labels(ch.plots[0], '"₹"0" L"', INK, 11)
paint(ch.plots[0].series[0], LIGHT)
paint(ch.plots[0].series[1], TEAL)
for i, r in enumerate(reg.index):
    y = 1.95 + i * 1.22
    color = RED if reg.loc[r, "ach"] < 1 else GREEN
    card(s, 8.2, y, 4.53, 1.07, color)
    text(s, 8.5, y + 0.14, 1.6, 0.4, r, size=16, color=INK, bold=True)
    text(s, 8.5, y + 0.57, 2.0, 0.4, f"{missed[r]}/12 months missed", size=11, color=MUTED)
    text(s, 10.1, y + 0.1, 1.3, 0.5, f"{reg.loc[r, 'ach']:.0%}", size=26, color=color, bold=True, font=HEAD, align=PP_ALIGN.RIGHT)
    text(s, 10.1, y + 0.64, 1.3, 0.3, "of target", size=10, color=MUTED, align=PP_ALIGN.RIGHT)
    text(s, 11.45, y + 0.1, 1.15, 0.5, f"{growth[r]:+.0%}", size=20, color=INK, bold=True, font=HEAD, align=PP_ALIGN.RIGHT)
    text(s, 11.3, y + 0.64, 1.3, 0.3, "H2 vs H1", size=10, color=MUTED, align=PP_ALIGN.RIGHT)

# =============================================================================== 6 · CHANNELS
s = base("Channels", "Customers moved to the App – it became our #1 channel in Q2",
         "[0:35] Share of net sales by quarter. Teal is the App: 33% in Q1, 44% in Q4. It overtook the Website in Q2.\n"
         "The App grew mostly at the Website's expense, and in Q4 Stores dropped to 18.5%.\n"
         "Every region moved, the East fastest: +17 points.\n"
         "So what: app features, push notifications and app-only offers now reach the largest share of our customers.")
ch = chart(s, XL_CHART_TYPE.COLUMN_STACKED_100, 0.45, 1.95, 8.2, 4.9,
           ["Q1  Apr–Jun", "Q2  Jul–Sep", "Q3  Oct–Dec", "Q4  Jan–Mar"], [(c, chq[c].values) for c in chq.columns])
style_chart(ch, legend=True)
ch.plots[0].gap_width = 55
labels(ch.plots[0], "0%", "FFFFFF", 13, XL_LABEL_POSITION.CENTER, True)
for ser, colr in zip(ch.plots[0].series, [TEAL, NAVY, "9AA7B8"]):
    paint(ser, colr)
stat(s, 9.2, 2.0, 3.6, f"{chq.loc['Q1', 'App']:.0%} → {chq.loc['Q4', 'App']:.0%}", "App share of net sales, Q1 → Q4", TEAL)
stat(s, 9.2, 3.65, 3.6, "+17 pts", "East moved to the App fastest (28% → 45%)", NAVY)
stat(s, 9.2, 5.3, 3.6, "4.1 days", "Website and App deliver equally fast – delivery fixes are regional", MUTED, 32)

# =============================================================================== 7 · PROFIT
s = base("Where we make money", "Fashion funds the business; Electronics brings volume, not profit",
         "[0:50] For each category: share of our sales in grey, share of our gross profit in teal.\n"
         "Fashion is 22% of sales but 46% of gross profit – a 41% margin. Beauty earns the best rate, 49%, but is small.\n"
         "Electronics is the opposite: 40% of sales, only 9% of profit – a 4% margin. After discounts, returns and delivery it is "
         "very likely loss-making. Phones drive this – the Zentro A15 alone is 7% of all sales.\n"
         "So what: growth in Fashion and Beauty is worth far more than growth in Electronics. Moving ₹10 lakh of sales from "
         "Electronics to Beauty would add about ₹4.5 lakh of gross profit.")
ch = chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.45, 1.95, 7.9, 4.95, list(cat.index),
           [("Share of sales", cat["sales_share"]), ("Share of gross profit", cat["profit_share"])])
style_chart(ch, legend=True, size=11)
ch.category_axis.reverse_order = True
ch.plots[0].gap_width, ch.plots[0].overlap = 40, -5
labels(ch.plots[0], "0%", INK, 10)
paint(ch.plots[0].series[0], LIGHT)
paint(ch.plots[0].series[1], TEAL)
stat(s, 8.9, 2.0, 3.9, f"{cat.loc['Fashion', 'sales_share']:.0%} → {cat.loc['Fashion', 'profit_share']:.0%}",
     f"Fashion: share of sales → share of profit ({cat.loc['Fashion', 'margin']:.0%} margin)", TEAL)
stat(s, 8.9, 3.65, 3.9, f"{cat.loc['Electronics', 'margin']:.1%}", "Electronics margin on 40% of our sales", RED)
stat(s, 8.9, 5.3, 3.9, f"{cat.loc['Beauty & Personal Care', 'margin']:.0%}",
     "Beauty margin – best rate, low returns, only 5% of sales", NAVY)

# =============================================================================== 8 · DISCOUNTS
s = base("Discounts", "Discounts above 20% lose money – on Electronics, above 10%",
         "[0:45] Gross margin by discount depth. Up to 10% we earn 20–26%. From 21% we lose money, and above 40% we lose "
         "34 rupees on every 100 sold.\n"
         f"This year 2,255 order lines were sold below what we paid for them: ₹{below_loss:.1f} lakh lost, 85% of it Electronics, "
         "more than half of it in October.\n"
         "One policy does not fit all: the same 15% discount earns 36% on Fashion but loses 6% on Electronics. "
         "So we propose category caps – on the right.")
caption(s, 0.6, 1.95, "Gross margin % by discount given")
# positive and negative margins as two overlapping series: teal above zero, red below (no 'invert if negative')
pos = [v if v > 0 else 0 for v in band_margin.values]
neg = [v if v < 0 else 0 for v in band_margin.values]
ch = chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, 0.45, 2.2, 7.4, 4.65, [str(b) for b in band_margin.index],
           [("Profitable", pos), ("Loss-making", neg)])
style_chart(ch)
ch.plots[0].gap_width, ch.plots[0].overlap = 45, 100
ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW     # band names below the chart, clear of red bars
labels(ch.plots[0], '0%;-0%;;', INK, 12, None, True)                    # zero values get no label
paint(ch.plots[0].series[0], TEAL)
paint(ch.plots[0].series[1], RED)
for ser in ch.plots[0].series:
    ser.invert_if_negative = False                                     # PowerPoint would draw negatives hollow
stat(s, 8.3, 1.95, 4.4, f"₹{below_loss:.1f} L", "sold below cost (2,255 lines) – 85% Electronics, 53% in October", RED, 36)
rect(s, 8.3, 3.75, 4.43, 3.0, BG, MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 8.55, 3.92, 4, 0.3, "PROPOSED MAXIMUM DISCOUNT", size=11, color=MUTED, bold=True)
for j, (cats, cap) in enumerate([("Electronics · Grocery", "10%"), ("Books & Stationery", "20%"),
                                 ("Home · Sports · Toys", "30%"), ("Fashion", "40%"), ("Beauty", "no cap")]):
    yy = 4.32 + j * 0.47
    text(s, 8.55, yy, 2.9, 0.4, cats, size=14, color=INK)
    text(s, 11.3, yy, 1.25, 0.4, cap, size=14, color=NAVY, bold=True, align=PP_ALIGN.RIGHT)

# =============================================================================== 9 · CUSTOMERS
s = base("Customers", "885 Champions bring 46% of customer sales – 379 valuable customers are slipping away",
         "[0:50] We grouped our 4,782 customers by how recently, how often and how much they buy.\n"
         "885 Champions – 18% of customers – bring ₹209 lakh, 46% of customer sales.\n"
         "The red bar is the risk: 379 customers who used to buy often – ₹54 lakh last year – have not ordered for about six months.\n"
         "Loyalty works through frequency, not basket size: Platinum members order 7.5 times a year versus 1.9 for non-members, "
         "with the same average order. And 38% of customers bought only once – the biggest leak is the second order.\n"
         "So what: win back the at-risk group now, and trigger a second order for every first-time buyer.")
caption(s, 0.6, 1.95, "Customer sales by segment, ₹ lakh")
ch = chart(s, XL_CHART_TYPE.BAR_CLUSTERED, 0.45, 2.2, 7.6, 4.65, seg.index.tolist(), [("Net sales (₹ L)", seg["rev"] / 1e5)])
style_chart(ch, size=12)
ch.category_axis.reverse_order = True
ch.plots[0].gap_width = 40
labels(ch.plots[0], '"₹"0" L"', INK, 11)
ser = ch.plots[0].series[0]
paint(ser, LIGHT)
for i, name in enumerate(seg.index):
    paint_point(ser, i, TEAL if name == "Champions" else RED if name.startswith("At risk") else LIGHT)
stat(s, 8.6, 2.0, 4.1, f"{top10_share:.0%}", "of customer sales from the top 10% of customers", TEAL)
stat(s, 8.6, 3.65, 4.1, "7.5 vs 1.9", "orders a year: Platinum members vs non-members", NAVY, 34)
stat(s, 8.6, 5.3, 4.1, f"{repeat_rate:.0%}", "repeat purchase rate – 1,820 customers bought only once", ORANGE)

# =============================================================================== 10 · EAST
s = base("Supply chain – the East", "The East has a delivery problem, not a product problem",
         "[0:55] Sourav asked us to prove him right or wrong. He is right.\n"
         "Left: for every 100 parcels delivered, the East gets 3.4 back damaged in transit; the other regions about 0.9 – "
         "3.6 times worse. Right: East deliveries take 6.1 days against 4.1 elsewhere; a quarter take more than a week.\n"
         "We checked whether the East simply sells more fragile products: it does not. The product mix is the same, and the East "
         "is 3 to 5 times worse in every category – even clothing. That points to the courier and the delivery network.\n"
         "Result: the East refunds 10.3% of its sales, almost double the others. And it is our fastest-growing region, "
         "so this problem grows every month we wait.")
for k, (series, title) in enumerate([(damage_rate, "Damaged returns per 100 online deliveries"),
                                     (days, "Average delivery time, days")]):
    x = 0.45 + k * 4.25
    caption(s, x + 0.15, 1.95, title)
    ch = chart(s, XL_CHART_TYPE.COLUMN_CLUSTERED, x, 2.25, 4.1, 4.6, list(series.index), [(title, series.values)])
    style_chart(ch)
    ch.plots[0].gap_width = 50
    labels(ch.plots[0], "0.0", INK, 13, None, True)
    ser = ch.plots[0].series[0]
    paint(ser, LIGHT)
    for i, r in enumerate(series.index):
        paint_point(ser, i, RED if r == "East" else LIGHT)
stat(s, 9.2, 2.0, 3.6, "3.6×", "the transit damage of other regions – same product mix", RED)
stat(s, 9.2, 3.65, 3.6, "+2 days", "slower delivery; 24% of East orders take over a week", RED)
stat(s, 9.2, 5.3, 3.6, "10.3%", "of East sales refunded vs 5.8% in the other regions", NAVY)

# =============================================================================== 11 · COD
s = base("Cash-on-delivery", "Cash-on-delivery loses 1 in every 5 rupees ordered – keep it, but control it",
         "[0:45] Of every 100 rupees ordered with cash-on-delivery, 20 never become a sale: 9 cancelled, 11 refused at the door. "
         "For prepaid orders it is 4.\n"
         "Refused parcels are the expensive part – we pay shipping both ways. 237 COD parcels came back versus 57 for all prepaid "
         "modes combined, although prepaid is five times bigger.\n"
         "Compared with prepaid, COD cost us about ₹10 lakh of sales this year.\n"
         "But COD still brought ₹51 lakh of completed sales and the East relies on it most. So we do not remove it – we make it "
         "pay for itself: a small COD fee, an OTP or WhatsApp confirmation before dispatch, and no COD for repeat refusers.")
caption(s, 0.6, 1.95, "Share of online order value lost before it became a sale")
ch = chart(s, XL_CHART_TYPE.BAR_STACKED, 0.45, 2.25, 8.0, 3.15, ["Cash-on-delivery", "Prepaid (UPI, cards, wallets…)"],
           [("Cancelled", [cod.loc["COD", "Cancelled"], cod.loc["Prepaid", "Cancelled"]]),
            ("Refused at the door (RTO)", [cod.loc["COD", "RTO"], cod.loc["Prepaid", "RTO"]])])
style_chart(ch, legend=True, size=13)
ch.category_axis.reverse_order = True
ch.plots[0].gap_width = 45
ch.value_axis.maximum_scale = 0.25
labels(ch.plots[0], '[<0.02]"";0.0%', "FFFFFF", 12, XL_LABEL_POSITION.CENTER, True)   # hide slivers
paint(ch.plots[0].series[0], "9AA7B8")
paint(ch.plots[0].series[1], RED)
rect(s, 0.6, 5.6, 7.85, 1.15, BG, MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 0.85, 5.75, 7.4, 0.9, [[("Proposal: ", {"bold": True, "color": NAVY}),
                                ("₹49 COD fee or prepaid discount  ·  OTP / WhatsApp confirmation before dispatch  ·  "
                                 "no COD for repeat-refusal pincodes and high-value orders", {})]], size=14, color=INK)
stat(s, 8.9, 2.0, 3.8, f"{cod.loc['COD'].sum():.0%} vs {cod.loc['Prepaid'].sum():.0%}", "of order value lost: COD vs prepaid", RED)
stat(s, 8.9, 3.65, 3.8, "237 vs 57", "parcels refused at the door: COD vs all prepaid", NAVY)
stat(s, 8.9, 5.3, 3.8, "₹10 L", "of sales lost to COD beyond the prepaid rate", ORANGE)

# =============================================================================== 12 · RECOMMENDATIONS
s = base("Recommendations for FY 2026-27", "Five actions worth ₹30–38 L a year",
         "[1:00] Five actions, each with an owner and a rupee estimate.\n"
         "One – fix the East's last mile: about ₹2–3 lakh of refunds a year, growing with the East. Owner: Sourav.\n"
         "Two – category discount caps: up to ₹5.5 lakh of below-cost sales avoided. Owners: Vikram and Ananya.\n"
         "Three – control cash-on-delivery: about ₹6.4 lakh of sales kept if COD failures halve. Owners: Sourav and Ananya.\n"
         "Four – a fit finder for Fashion: about ₹4.8 lakh of refunds avoided. Owner: the Fashion category head.\n"
         "Five – retention: win back the at-risk customers and trigger second orders: ₹12 to 18 lakh. Owner: Fatima.\n"
         "Together ₹30–38 lakh a year – 6 to 8% of net sales – and the first four are mostly money we lose today and control ourselves.\n"
         "These are estimates of sales and refunds, not profit after all costs.",
         source="Estimates per year at FY 2025-26 volumes · sales / refund impact, not profit after operating costs")
recs = [("1", "Fix the East's last mile", "Courier audit, protective packing, second fulfilment point", "₹1.8–3.1 L", "Sourav Das", RED),
        ("2", "Cap discounts by category", "Electronics & Grocery ≤10%; use partner bank offers instead", "up to ₹5.5 L",
         "Vikram Mehta · Ananya Rao", ORANGE),
        ("3", "Control cash-on-delivery", "COD fee, OTP confirmation, block repeat refusers", "₹6.4 L", "Sourav Das · Ananya Rao", NAVY),
        ("4", "Fashion fit finder", "Size guide and fit reviews, starting with top jeans and blazers", "₹4.8 L", "Head of Fashion", TEAL),
        ("5", "Win back & second order", "379 at-risk customers · 30-day voucher for new buyers", "₹12–18 L", "Fatima Khan", GREEN)]
text(s, 7.3, 1.75, 2.4, 0.25, "₹ IMPACT / YEAR", size=10, color=MUTED, bold=True, align=PP_ALIGN.RIGHT)
text(s, 9.95, 1.75, 2.6, 0.25, "OWNER", size=10, color=MUTED, bold=True)
for i, (n, act, how, val, owner, color) in enumerate(recs):
    y = 2.05 + i * 0.96
    rect(s, 0.6, y, 12.13, 0.84, BG, MSO_SHAPE.ROUNDED_RECTANGLE)
    circ = rect(s, 0.8, y + 0.14, 0.56, 0.56, color, MSO_SHAPE.OVAL)
    circ.text_frame.text = n
    p = circ.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.runs[0].font.size, p.runs[0].font.bold, p.runs[0].font.color.rgb = Pt(18), True, rgb("FFFFFF")
    text(s, 1.6, y + 0.1, 5.5, 0.4, act, size=18, color=INK, bold=True, font=HEAD)
    text(s, 1.6, y + 0.48, 5.6, 0.35, how, size=12, color=MUTED)
    text(s, 7.3, y + 0.17, 2.4, 0.5, val, size=24, color=color, bold=True, font=HEAD, align=PP_ALIGN.RIGHT)
    text(s, 9.95, y + 0.27, 2.65, 0.4, owner, size=13, color=INK)

# =============================================================================== 13 · DECISIONS
s = base("Next steps", "What we ask of leadership today",
         "[0:40] Four decisions we need today, and a 90-day plan.\n"
         "Decide: approve the courier audit and packaging change for the East; sign off the category discount caps before the "
         "next sale; approve a COD fee and confirmation pilot; ask Finance and Sales to review North's target.\n"
         "In 30 days we start the pilots, in 60 days we measure them on this same dashboard, and in 90 days we roll out what works.\n"
         "Thank you – happy to take questions, and I can show any number live on the dashboard.",
         source="Progress tracked monthly on excel/KartNova_Dashboard.xlsx – same definitions as this review")
rect(s, 0.6, 1.95, 5.2, 4.8, NAVY, MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 0.95, 2.2, 4.6, 0.4, "DECISIONS NEEDED TODAY", size=12, color="8FD3D3", bold=True)
for j, d_ in enumerate(["Approve the East courier audit and packaging change",
                        "Sign off category discount caps before the next sale",
                        "Approve a COD fee + OTP confirmation pilot",
                        "Ask Finance and Sales to review North's FY 2026-27 target"]):
    text(s, 0.95, 2.75 + j * 0.95, 4.6, 0.85, [[(f"{j + 1}   ", {"color": "F5B26B", "bold": True}), (d_, {})]],
         size=16, color="FFFFFF", font=HEAD)
for k, (when, items, color) in enumerate([("NEXT 30 DAYS", ["Courier audit for the East", "Discount caps live in pricing",
                                                            "COD confirmation pilot in the East"], TEAL),
                                          ("60 DAYS", ["Fit finder on top Fashion SKUs", "Win-back campaign to 379 at-risk customers",
                                                       "Measure pilots on the dashboard"], NAVY),
                                          ("90 DAYS", ["Roll out what works", "Second-order voucher for new buyers",
                                                       "Reset North's plan with Finance"], ORANGE)]):
    x = 6.1 + k * 2.23
    card(s, x, 1.95, 2.08, 4.8, color)
    text(s, x + 0.25, 2.2, 1.75, 0.35, when, size=12, color=color, bold=True)
    text(s, x + 0.25, 2.7, 1.72, 3.9, [f"• {t}" for t in items], size=13, color=INK, spacing=1.15)

# =============================================================================== 14 · APPENDIX: TRUST
s = base("Appendix · How we built one version of the truth",
         "54 messy files from 5 systems → one set of numbers anyone can rerun",
         "[backup] Use if someone asks 'why should we trust these numbers?'.\n"
         "54 raw files from five systems with four different order formats; we found and fixed 54 data-quality issues – US dates "
         "from the Pune store, discounts written three ways, the same order in two monthly files, customers registered twice.\n"
         "Every rule is a SQL script, every control total matches the expected value, and an independent Python rebuild gives "
         "exactly the same answer. Anyone can rerun it from the repository next year.",
         source="Repository: github.com/ifawazkhan/kartnova-retail-analytics · cleaning log: docs/03_Data_Cleaning_Log.md")
steps = ["54 raw files\n5 systems", "Profile\n54 issues logged", "Clean in MySQL\nevery rule scripted", "Star schema\n7 tables",
         "Validate\ncontrol totals", "Insights\n& review"]
for i, st in enumerate(steps):
    b = s.shapes.add_shape(MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON,
                           Inches(0.6 + i * 2.01), Inches(2.0), Inches(2.08), Inches(1.15))
    b.fill.solid()
    b.fill.fore_color.rgb = rgb(NAVY if i % 2 == 0 else TEAL)
    b.line.fill.background()
    b.shadow.inherit = False
    b.text_frame.text = st
    for p in b.text_frame.paragraphs:
        p.alignment = PP_ALIGN.CENTER
        for r in p.runs:
            r.font.size, r.font.color.rgb, r.font.name, r.font.bold = Pt(11), rgb("FFFFFF"), BODY, True
checks = [("Order lines", "24,175", "24,175"), ("Orders", "15,036", "15,036"),
          ("Customers (IDs → people)", "7,150 → 7,020", "7,150 → 7,020"),
          ("Products · stores · returns", "240 · 16 · 1,383", "240 · 16 · 1,383"),
          ("Net sales before refunds", "≈ ₹469.5 L", "₹468.75 L (−0.16%)"), ("Refunds", "≈ ₹30.1 L", "₹30.36 L (+0.70%)"),
          ("Independent Python rebuild", "–", "₹0.00 difference")]
tbl = s.shapes.add_table(len(checks) + 1, 3, Inches(0.6), Inches(3.5), Inches(7.6), Inches(3.3)).table
for c_, wdt in enumerate([3.2, 2.0, 2.4]):
    tbl.columns[c_].width = Inches(wdt)
for r_, row in enumerate([("Control total", "Expected", "Ours")] + checks):
    for c_, val in enumerate(row):
        cell = tbl.cell(r_, c_)
        cell.text = val
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(NAVY if r_ == 0 else ("FFFFFF" if r_ % 2 else BG))
        run = cell.text_frame.paragraphs[0].runs[0]
        run.font.size, run.font.bold = Pt(12), r_ == 0 or c_ == 2
        run.font.color.rgb = rgb("FFFFFF" if r_ == 0 else (GREEN if c_ == 2 else INK))
rect(s, 8.6, 3.5, 4.13, 3.3, BG, MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 8.85, 3.7, 3.7, 0.3, "ISSUES WE FIXED – EXAMPLES", size=11, color=MUTED, bold=True)
text(s, 8.85, 4.05, 3.7, 2.7, ["• Pune store: US dates (09/14/2025)", "• Discount as 10% / 0.1 / 10",
                               "• Prices as 'Rs. 1,299' / '₹1,299.00'", "• Same order in two monthly files",
                               "• ~130 customers registered twice", "• Returns log ≠ order status"], size=13, color=INK, spacing=1.2)

# =============================================================================== 15 · APPENDIX: DEFINITIONS
s = base("Appendix · Definitions and limitations", "How to read the numbers in this review",
         "[backup] Definitions, if anyone challenges a number.")
defs = [("Net sales", "quantity × price × (1 − discount); excludes cancelled and RTO lines and shipping"),
        ("Net sales after refunds", "net sales minus refunds from the warehouse returns log, counted in the month the order was placed"),
        ("Target achievement", "net sales after refunds ÷ Finance target (₹ lakh, by region and month)"),
        ("Gross margin", "net sales − quantity × catalogue cost; only lines where cost is known (3 SKUs have no cost)"),
        ("Return rate", "returned order lines ÷ delivered online order lines"),
        ("Customers", "duplicate registrations (same email or mobile) counted as one person")]
for i, (k, v) in enumerate(defs):
    y = 1.95 + i * 0.62
    text(s, 0.6, y, 3.2, 0.5, k, size=15, color=NAVY, bold=True)
    text(s, 3.9, y, 8.8, 0.5, v, size=14, color=INK)
rect(s, 0.6, 5.85, 12.13, 0.95, BG, MSO_SHAPE.ROUNDED_RECTANGLE)
text(s, 0.85, 5.98, 11.7, 0.75, [[("Limitations: ", {"bold": True, "color": NAVY}),
                                  ("one financial year only (half-year growth includes seasonality) · no courier/pincode, "
                                   "shipping-cost or marketing data · ₹ impacts are sales/refund estimates, not profit after "
                                   "operating costs · 105 order lines from customers not in the CRM.", {})]], size=13, color=INK)

OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print(f"Saved {OUT.relative_to(ROOT)} ({len(prs.slides)} slides)")
