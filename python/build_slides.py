"""Build the 7-minute demo deck (Day 4): outputs/report/KartNova_FY2025-26_Presentation.pptx

8 slides following docs/06_Presentation_Guide.md, with speaker notes (script + timing) on every slide.
Charts come from python/report_charts.py; the dashboard screenshot from outputs/charts/dashboard.png.
Run from the repo root:  .venv/bin/python python/build_slides.py
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
CHARTS = ROOT / "outputs" / "charts"
OUT = ROOT / "outputs" / "report" / "KartNova_FY2025-26_Presentation.pptx"
NAVY, TEAL, ORANGE, GREY, WHITE = (RGBColor(0x1F, 0x3A, 0x5F), RGBColor(0x1C, 0x8C, 0x8C),
                                   RGBColor(0xE0, 0x7A, 0x1F), RGBColor(0x5A, 0x64, 0x76), RGBColor(0xFF, 0xFF, 0xFF))

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def text(slide, x, y, w, h, lines, size=18, color=NAVY, bold=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, line in enumerate([lines] if isinstance(lines, str) else lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size, p.font.color.rgb, p.font.bold = Pt(size), color, bold
        p.space_after = Pt(6)
    return box


def slide(title, notes, subtitle=None):
    s = prs.slides.add_slide(BLANK)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(1.0))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    text(s, 0.4, 0.15, 12.5, 0.8, title, size=26, color=WHITE, bold=True)
    if subtitle:
        text(s, 0.4, 1.1, 12.5, 0.6, subtitle, size=16, color=GREY)
    s.notes_slide.notes_text_frame.text = notes
    return s


def image(s, name, x, y, w=None, h=None):
    p = CHARTS / name
    if p.exists():
        s.shapes.add_picture(str(p), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    else:
        text(s, x, y, w or 6, 1, f"[ add {name} ]", size=14, color=ORANGE)


def card(s, x, y, label, value, color=NAVY):
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(2.0), Inches(1.4))
    box.fill.solid()
    box.fill.fore_color.rgb = color
    box.line.fill.background()
    tf = box.text_frame
    tf.paragraphs[0].text = value
    tf.paragraphs[0].font.size, tf.paragraphs[0].font.bold, tf.paragraphs[0].font.color.rgb = Pt(26), True, WHITE
    p = tf.add_paragraph()
    p.text = label
    p.font.size, p.font.color.rgb = Pt(12), WHITE


# 1. Title (0:20)
s = slide("KartNova Retail · FY 2025-26 Performance Review",
          "0:20 – Lead with the answer: 99% of target, but profit, East logistics and COD need fixing. Then: 'Here is how we got one version of the truth.'",
          "Analytics Bootcamp · ifawazkhan · Strategy offsite pre-read")
text(s, 0.6, 2.3, 12, 2.5, ["₹438 L net sales after refunds – 99% of target.",
                            "But Fashion earns half the profit, a third of Electronics sales lose money,",
                            "and the fast-growing East is held back by its last mile."], size=28, bold=True)
text(s, 0.6, 6.6, 12, 0.5, "KartNova Retail is a fictional company; all data is synthetic.", size=12, color=GREY)

# 2. Data challenge (1:00)
s = slide("The data challenge: 54 messy files → one trusted number",
          "1:00 – 5 systems, 4 order layouts. Show 3 before/after examples. Stress control totals: every count matches, net sales within 0.2%, "
          "and an independent pandas pipeline gives the same answer to the paisa.")
text(s, 0.5, 1.3, 6.3, 5.5, [
    "• 54 raw files from 5 systems · 27,178 order rows · 54 issues logged (DQ-01…54)",
    "• Before → after:",
    "   '09/14/2025' (Pune US date) → 14 Sep 2025",
    "   'Rs. 1,299' / '₹1,299.00' → 1299.00",
    "   discount '10%' / '0.1' / '10' → 10 %",
    "   C2747 · CUST-02747 · c02747 → C02747",
    "• Latest monthly file wins: 2,925 old versions superseded",
    "• ~130 people registered twice → 7,020 real customers"], size=17)
text(s, 7.1, 1.3, 5.8, 0.5, "Control totals – all met", size=20, bold=True, color=TEAL)
text(s, 7.1, 1.9, 5.8, 4.5, [
    "Order lines   24,175 ✓", "Orders        15,036 ✓", "Customers     7,150 IDs / 7,020 people ✓",
    "Products 240 · Stores 16 · Returns 1,383 ✓", "Net sales ₹468.75 L (−0.16 %) ✓", "Refunds ₹30.36 L (+0.70 %) ✓",
    "pandas vs MySQL: ₹0.00 difference"], size=17)

# 3. Pipeline (0:40)
s = slide("Pipeline: reproducible from the README",
          "0:40 – One flow, every step scripted and committed. Copilot drafted code; every suggestion was checked with a count (14 log entries, 13 errors caught).")
steps = ["raw_data\n54 files", "Power Query /\npandas profile", "MySQL staging\nstg_* (text)", "Star schema\ndim_* + fact_*",
         "Views\nvw_*", "Excel / Power BI\ndashboard"]
for i, st in enumerate(steps):
    b = s.shapes.add_shape(MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON, Inches(0.4 + i * 2.1), Inches(2.4), Inches(2.1), Inches(1.4))
    b.fill.solid()
    b.fill.fore_color.rgb = TEAL if i % 2 else NAVY
    b.line.fill.background()
    b.text_frame.text = st
    for p in b.text_frame.paragraphs:
        p.font.size, p.font.color.rgb, p.font.bold = Pt(13), WHITE, True
text(s, 0.5, 4.4, 12.3, 2.5, [
    "GitHub: one branch + PR per day (Day-1…Day-4), release v1.0 · Copilot: 14 logged prompts, 13 errors caught by checking the output",
    "Every rule tagged with a DQ-ID · rows flagged, never silently deleted · whole build reruns in ~10 seconds"], size=16, color=GREY)

# 4. KPIs (0:40)
s = slide("Headline KPIs – FY 2025-26",
          "0:40 – Read only three: ₹438 L after refunds = 99% of target; 19.7% margin; 7.9% returns. North's ₹12 L gap is the whole miss.")
for i, (lab, val, col) in enumerate([("Net sales", "₹468.8 L", NAVY), ("After refunds", "₹438.4 L", TEAL),
                                     ("Target achieved", "99.1 %", NAVY), ("Gross margin", "19.7 %", TEAL),
                                     ("Return rate", "7.9 %", NAVY), ("Orders · AOV", "14,141 · ₹3,315", TEAL)]):
    card(s, 0.45 + i * 2.1, 1.5, lab, val, col)
image(s, "report_region_target.png", 2.2, 3.1, h=4.2)

# 5. Three insights (2:00)
s = slide("Three insights",
          "2:00 – 40 seconds each. (1) Profit is in Fashion, discounts destroy Electronics margin. (2) Sourav was right: East damage 3.6×, +2 delivery days, "
          "same product mix → courier. (3) COD loses 20% of its value vs 4% prepaid.")
image(s, "report_category_margin.png", 0.2, 1.2, w=6.5)
image(s, "report_east_logistics.png", 6.7, 1.2, w=6.5)
image(s, "report_cod.png", 3.5, 4.3, h=3.1)
text(s, 0.3, 4.5, 3.2, 2.8, ["1 Fashion = 46% of profit; Electronics 4% margin, ₹5.8 L sold below cost"], size=14, bold=True)
text(s, 9.9, 4.5, 3.3, 2.8, ["2 East: 3.4 damaged / 100 deliveries vs 0.9 · 6.1 days vs 4.1", "3 COD: ₹10 L lost vs prepaid"], size=14, bold=True)

# 6. Live demo (1:30)
s = slide("Live dashboard demo",
          "1:30 – Open excel/KartNova_Dashboard.xlsx. Answer Sourav live: Region = East → return rate 11.5% (vs 7.9%), WH-KOL bar dominated by red "
          "'Damaged in transit'. Then Category = Fashion → 41% margin, 19.6% returns. Reset to All.")
image(s, "dashboard.png", 1.2, 1.2, h=5.9)

# 7. Recommendations (0:50)
s = slide("Recommendations for FY 2026-27 – ₹30–38 L a year",
          "0:50 – Read the ₹ column. #1–#4 are loss avoidance under our control (~₹18–20 L); #5 is growth. Ask for owners' sign-off.")
rows = [("#", "Action", "₹ impact / yr", "Owner"),
        ("1", "Fix East last mile (courier audit, packing, 2nd FC)", "₹1.8–3.1 L refunds", "Sourav"),
        ("2", "Category discount caps (Electronics & Grocery ≤10%)", "up to ₹5.5 L", "Vikram + Ananya"),
        ("3", "Control COD: fee, OTP confirm, block repeat-RTO pincodes", "₹6.4 L net sales", "Sourav + Ananya"),
        ("4", "Fashion fit finder & size guide", "₹4.8 L refunds", "Fashion head"),
        ("5", "Win back 379 at-risk + second-order voucher", "₹12–18 L", "Fatima")]
tbl = s.shapes.add_table(len(rows), 4, Inches(0.5), Inches(1.4), Inches(12.3), Inches(4.2)).table
for r, row in enumerate(rows):
    for c, val in enumerate(row):
        cell = tbl.cell(r, c)
        cell.text = val
        cell.text_frame.paragraphs[0].font.size = Pt(16 if r else 15)
        cell.text_frame.paragraphs[0].font.bold = r == 0
for c, w in enumerate([0.6, 7.0, 2.6, 2.1]):
    tbl.columns[c].width = Inches(w)
text(s, 0.5, 6.0, 12.3, 1, "Also: review North's target with Finance – missed all 12 months, new-customer acquisition halved in H2.", size=15, color=GREY)

# 8. Lessons (0:20)
s = slide("Lessons & next steps",
          "0:20 – Automate the monthly refresh; get cost for 3 SKUs and courier/pincode data; schedule the pipeline.")
text(s, 0.6, 1.5, 12, 5, [
    "• Trace real rows, not just totals – that is how we caught the paise bug and the Q1 margin trap.",
    "• Next year: schedule the pipeline (scripts already rerun end-to-end), add courier & pincode data, fix 3 missing costs in the catalogue.",
    "• Fix at source: one date format and one discount format in every regional system; dedupe customers at sign-up.",
    "Repo: github.com/ifawazkhan/kartnova-retail-analytics · release v1.0"], size=20)

OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print(f"Saved {OUT.relative_to(ROOT)} ({len(prs.slides)} slides)")
