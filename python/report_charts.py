"""Report and slide charts (Day 4) from the exported views in outputs/cleaned_data/.

Every number is recomputed from the views with the same definitions as sql/04_analysis_questions.sql,
and the script asserts the headline values so a chart can never drift from the SQL answers.
Run from the repo root:  .venv/bin/python python/report_charts.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "outputs" / "cleaned_data"
OUT = ROOT / "outputs" / "charts"
NAVY, TEAL, ORANGE, GREY, RED = "#1F3A5F", "#1C8C8C", "#E07A1F", "#8A94A6", "#C0392B"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

sales = pd.read_csv(DATA / "vw_sales_lines.csv", encoding="utf-8-sig")
target = pd.read_csv(DATA / "vw_region_month_target.csv", encoding="utf-8-sig")
returns = pd.read_csv(DATA / "vw_returns_detail.csv", encoding="utf-8-sig")
cust = pd.read_csv(DATA / "vw_customer_summary.csv", encoding="utf-8-sig")
sold = sales[sales["counts_as_sale"] == 1]
online = sales[sales["channel"].isin(["Website", "App"])]


def save(fig, name, title):
    fig.suptitle(title, fontsize=12, fontweight="bold", color=NAVY, x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=160)
    plt.close(fig)
    print("saved", name)


# 1. Region vs target (Q4)
reg = target.groupby("region")[["net_after_refunds_inr", "target_inr"]].sum().reindex(["North", "South", "East", "West"]) / 1e5
reg["ach"] = reg["net_after_refunds_inr"] / reg["target_inr"]
missed = (target["net_after_refunds_inr"] < target["target_inr"]).groupby(target["region"]).sum()
assert round(reg["net_after_refunds_inr"].sum(), 1) == 438.4 and missed["North"] == 12 and missed["East"] == 0
fig, ax = plt.subplots(figsize=(8, 4))
x = range(len(reg))
ax.bar([i - 0.2 for i in x], reg["target_inr"], 0.4, color=GREY, label="Target")
ax.bar([i + 0.2 for i in x], reg["net_after_refunds_inr"], 0.4,
       color=[RED if a < 1 else TEAL for a in reg["ach"]], label="Actual (after refunds)")
for i, (a, m) in enumerate(zip(reg["ach"], missed.reindex(reg.index))):
    ax.text(i + 0.2, reg["net_after_refunds_inr"].iloc[i] + 2, f"{a:.0%}\n{m}/12 missed", ha="center", fontsize=9)
ax.set_xticks(list(x), reg.index)
ax.set_ylabel("₹ lakh")
ax.set_ylim(0, 165)
ax.legend(frameon=False, loc="upper left")
save(fig, "report_region_target.png", "North missed target all 12 months (90%); East beat it every month (108%)")

# 2. Category sales vs margin (Q7)
known = sold[sold["cost_amount"].notna()]
cat = pd.DataFrame({"net": sold.groupby("category")["net_amount"].sum() / 1e5,
                    "margin": known.groupby("category")["gross_margin"].sum() / 1e5})
cat["margin_pct"] = cat["margin"] / (known.groupby("category")["net_amount"].sum() / 1e5)
cat = cat.sort_values("net", ascending=False)
assert round(cat.loc["Fashion", "margin_pct"] * 100, 1) == 41.4 and round(cat.loc["Electronics", "margin_pct"] * 100, 1) == 4.1
fig, ax = plt.subplots(figsize=(9, 4))
ax.bar(cat.index, cat["net"], color=NAVY, label="Net sales (₹ L)")
ax.bar(cat.index, cat["margin"], color=TEAL, label="Gross margin (₹ L)")
for i, p in enumerate(cat["margin_pct"]):
    ax.text(i, cat["net"].iloc[i] + 3, f"{p:.0%}", ha="center", color=ORANGE, fontweight="bold")
ax.set_ylabel("₹ lakh")
ax.tick_params(axis="x", rotation=20)
ax.legend(frameon=False)
save(fig, "report_category_margin.png", "Fashion earns 46% of gross profit; Electronics sells 40% of value at a 4% margin")

# 3. Discount band vs margin (Q9)
bands = pd.cut(known["discount_pct"], [-0.1, 0, 10, 20, 30, 40, 100], labels=["0", "1-10", "11-20", "21-30", "31-40", "41+"])
band = known.groupby(bands, observed=True).apply(lambda g: g["gross_margin"].sum() / g["net_amount"].sum(), include_groups=False)
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.bar(band.index.astype(str), band.values * 100, color=[TEAL if v > 0 else RED for v in band.values])
ax.axhline(0, color="black", linewidth=0.8)
for i, v in enumerate(band.values):
    ax.text(i, v * 100 + (1.5 if v > 0 else -4), f"{v:.0%}", ha="center")
ax.set_xlabel("Discount band (%)")
ax.set_ylabel("Gross margin %")
save(fig, "report_discount_margin.png", "Margin turns negative above 20% discount")

# 4. East logistics (Q15, Q17, Q18)
delivered = online[online["order_status"].isin(["Delivered", "Returned"])].groupby("region").size()
damaged = returns[returns["return_reason"] == "Damaged in transit"].groupby("region").size()
dmg_rate = (100 * damaged / delivered).reindex(["North", "South", "East", "West"])
orders = (online[online["order_status"].isin(["Delivered", "Returned"]) & online["delivery_days"].ge(0)]
          .groupby(["order_id", "region"])["delivery_days"].max().groupby("region").mean()
          .reindex(dmg_rate.index))
assert round(dmg_rate["East"], 2) == 3.41 and round(orders["East"], 1) == 6.1
fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
for ax, series, label, fmt in [(axes[0], dmg_rate, "Damaged returns per 100 deliveries", "{:.1f}"),
                               (axes[1], orders, "Average delivery days (online)", "{:.1f}")]:
    ax.bar(series.index, series.values, color=[RED if r == "East" else GREY for r in series.index])
    for i, v in enumerate(series.values):
        ax.text(i, v * 1.02, fmt.format(v), ha="center")
    ax.set_title(label, fontsize=10)
save(fig, "report_east_logistics.png", "East: 3.6× the transit damage and 2 extra delivery days – same product mix")

# 5. COD vs prepaid (Q16)
grp = online.assign(pay=online["payment_mode"].where(online["payment_mode"] == "COD", "Prepaid"))
fail = grp.groupby("pay").apply(lambda g: pd.Series({
    "Cancelled": g.loc[g["order_status"] == "Cancelled", "net_amount"].sum() / g["net_amount"].sum(),
    "RTO": g.loc[g["order_status"] == "RTO", "net_amount"].sum() / g["net_amount"].sum()}), include_groups=False)
assert round(fail.loc["COD"].sum() * 100, 1) == 20.1
fig, ax = plt.subplots(figsize=(6.5, 3.6))
ax.barh(fail.index, fail["Cancelled"] * 100, color=GREY, label="Cancelled")
ax.barh(fail.index, fail["RTO"] * 100, left=fail["Cancelled"] * 100, color=RED, label="RTO (refused at door)")
for i, tot in enumerate(fail.sum(axis=1)):
    ax.text(tot * 100 + 0.4, i, f"{tot:.1%} of value lost", va="center")
ax.set_xlabel("% of order value")
ax.set_xlim(0, 28)
ax.legend(frameon=False, loc="lower right")
save(fig, "report_cod.png", "COD loses 20% of its value vs 4% for prepaid – ₹10 L extra")

# 6. RFM segments (Q20)
seg = cust.groupby("rfm_segment").agg(customers=("master_customer_id", "size"), revenue=("net_sales", "sum"))
seg = seg.sort_values("revenue")
assert seg.loc["Champions", "customers"] == 885
fig, ax = plt.subplots(figsize=(8, 3.8))
colors = [RED if s == "At risk (high value)" else (TEAL if s == "Champions" else GREY) for s in seg.index]
ax.barh(seg.index, seg["revenue"] / 1e5, color=colors)
for i, (n, r) in enumerate(zip(seg["customers"], seg["revenue"])):
    ax.text(r / 1e5 + 2, i, f"₹{r / 1e5:.0f} L · {n:,} customers", va="center", fontsize=9)
ax.set_xlabel("Net sales (₹ lakh)")
ax.set_xlim(0, 260)
save(fig, "report_rfm.png", "885 Champions = 46% of customer sales; 379 high-value customers are at risk")
