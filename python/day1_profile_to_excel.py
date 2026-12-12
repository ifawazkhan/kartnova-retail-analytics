"""Fill the Profiling_Day1 sheet (Day 1) from the raw / staged sources.

For every column of every source: rows, blanks, distinct values, "errors" (values that
do not match the expected clean pattern), 3 example bad values and the DQ-IDs from
docs/03_Data_Cleaning_Log.md. Nothing is cleaned.

Writes a working copy of the template -> excel/KartNova_Dashboard.xlsx (template untouched).
Run from the repo root:  .venv/bin/python python/day1_profile_to_excel.py
"""
import re
import shutil
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "excel" / "KartNova_Dashboard_TEMPLATE.xlsx"
WORKBOOK = ROOT / "excel" / "KartNova_Dashboard.xlsx"
STG = ROOT / "outputs" / "staging_csv"
RAW = ROOT / "raw_data"

DATE = r"\d{4}-\d{2}-\d{2}"                    # clean target: ISO date
MONEY = r"\d+(\.\d+)?"
SOURCES = {
    # name: (loader, {column: (valid regex, DQ-IDs)})
    "orders/all regions (orders_all_raw.csv)": (
        lambda: pd.read_csv(STG / "orders_all_raw.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig"),
        {"order_id": (r"KN[NSEW]\d{9}", "DQ-01,02,03,05,08"), "line_no": (r"[1-9]", "DQ-02"),
         "order_date": (r"\d{2}/\d{2}/\d{4}", "DQ-11..15"), "customer_id": (r"(C\d{5})?", "DQ-24"),
         "store_code": (r"[NSEW]-[A-Z]{3}-\d{2}", "DQ-22"), "channel": (r"Website|App|Store", "DQ-19"),
         "sku": (r"KN-[A-Z]{2}-\d{4}", "DQ-23"), "product_name": (r".+", "DQ-37"),
         "quantity": (r"[1-9]\d?", "DQ-18"), "unit_price": (MONEY, "DQ-16"),
         "discount": (r"\d{1,2}(\.\d+)?", "DQ-17"), "shipping_fee": (r"(\d+(\.\d+)?)?", "DQ-26"),
         "payment_mode": (r"UPI|Credit Card|Debit Card|COD|Net Banking|Wallet|EMI|Cash", "DQ-20"),
         "order_status": (r"Delivered|Shipped|Pending|Cancelled|Returned|RTO", "DQ-21"),
         "delivery_date": (r"(\d{2}/\d{2}/\d{4})?", "DQ-11"), "ship_pincode": (r"([1-9]\d{5})?", "DQ-25"),
         "file_month": (r"\d{4}-\d{2}", "DQ-07")}),
    "customers/master (xlsx)": (
        lambda: pd.read_csv(STG / "customers_master.csv", dtype=str, keep_default_na=False),
        {"Customer ID": (r"C\d{5}", "DQ-28,29"), "Customer Name": (r".+", ""),
         "Gender": (r"M|F|Other|Unknown", "DQ-31"), "Date of Birth": (DATE, "DQ-36"),
         "Email": (r"[^@\s]+@[^@\s]+\.[a-z.]+", "DQ-35"), "Mobile": (r"[6-9]\d{9}", "DQ-35"),
         "City": (r"[A-Z][a-z]+( [A-Z][a-z]+)*", "DQ-34"), "State": (r"[A-Z][a-z]+( [A-Z][a-z]+)*", "DQ-34"),
         "Signup Date": (DATE, "DQ-36"), "Loyalty Tier": (r"Platinum|Gold|Silver|None", "DQ-32"),
         "Marketing Opt-In": (r"Yes|No", "DQ-33")}),
    "customers/delta (csv)": (
        lambda: pd.read_csv(RAW / "customers/delta/crm_delta_2026Q1.csv", dtype=str, keep_default_na=False),
        {"cust_id": (r"C\d{5}", "DQ-30"), "gender": (r"M|F|Other|Unknown", "DQ-31"),
         "email": (r"[^@\s]+@[^@\s]+\.[a-z.]+", "DQ-35"), "phone": (r"[6-9]\d{9}", "DQ-35"),
         "city": (r"[A-Z][a-z]+( [A-Z][a-z]+)*", "DQ-34"), "signup_dt": (DATE, "DQ-36"),
         "tier": (r"Platinum|Gold|Silver|None", "DQ-32"), "opt_in": (r"Yes|No", "DQ-33"),
         "last_modified": (DATE, "DQ-30")}),
    "products (xlsx)": (
        lambda: pd.read_csv(STG / "product_catalogue.csv", dtype=str, keep_default_na=False),
        {"SKU": (r"KN-[A-Z]{2}-\d{4}", "DQ-37"), "Category": (
            r"Electronics|Home & Kitchen|Fashion|Beauty & Personal Care|Grocery & Gourmet|"
            r"Sports & Fitness|Books & Stationery|Toys & Baby", "DQ-38"),
         "Sub-Category": (r"[A-Z].*\S", "DQ-38"), "MRP": (MONEY, "DQ-39"), "Cost Price": (MONEY, "DQ-39"),
         "Launch Date": (DATE, "DQ-36"), "Status": (r"Active|Discontinued", ""),
         "Last Updated": (DATE, "DQ-37")}),
    "returns (txt, pipe)": (
        lambda: pd.read_csv(RAW / "returns/returns_log_FY2025-26.txt", sep="|", dtype=str,
                            keep_default_na=False, skip_blank_lines=False),
        {"return_id": (r"RT\d{6}", "DQ-03,40"), "order_ref": (r"KN[NSEW]\d{9}", "DQ-41,42"),
         "sku": (r"KN-[A-Z]{2}-\d{4}", "DQ-23"), "return_date": (DATE, "DQ-44"),
         "return_reason": (r"Damaged in transit|Wrong item delivered|Size/fit issue|"
                           r"Quality not as expected|Changed mind|Late delivery", "DQ-43"),
         "refund_amt": (MONEY, "DQ-44"), "item_condition": (r"Resaleable|Opened|Damaged", "DQ-44"),
         "processed_by": (r"WH-(DEL|BLR|KOL|MUM)", "")}),
    "reference/stores (csv)": (
        lambda: pd.read_csv(RAW / "reference/stores_master.csv", dtype=str, keep_default_na=False),
        {"store_code": (r"[NSEW]-[A-Z]{3}-\d{2}", "DQ-05,22"), "city": (r"[A-Z][a-z]+", "DQ-27"),
         "region": (r"North|South|East|West", "DQ-27"), "opened_on": (DATE, "DQ-27")}),
    "reference/targets (xlsx)": (
        lambda: pd.read_csv(STG / "regional_targets_wide.csv", dtype=str, keep_default_na=False),
        {"Region": (r"North|South|East|West", "DQ-46"), "Apr-25": (MONEY, "DQ-46 (lakh, wide)")}),
}


def profile():
    out = []
    for source, (load, rules) in SOURCES.items():
        df = load()
        for col in df.columns:
            s = df[col].astype(str)
            pattern, dq = rules.get(col, (None, ""))
            bad = s[~s.str.fullmatch(pattern)] if pattern else s.iloc[0:0]
            examples = " · ".join(f"`{v}`" if v.strip() == v and v else repr(v)
                                  for v in bad.value_counts().index[:3])
            out.append([source, col, len(s), int((s.str.strip() == "").sum()), s.nunique(),
                        len(bad) if pattern else None, examples, dq])
    return out


def main():
    rows = profile()
    if not WORKBOOK.exists():
        shutil.copy(TEMPLATE, WORKBOOK)
    wb = openpyxl.load_workbook(WORKBOOK)
    ws = wb["Profiling_Day1"]
    ws["A1"] = ("Day 1 – column profiling of every raw source (generated by python/day1_profile_to_excel.py). "
                "Errors = values that do not match the expected clean format. Issue IDs → docs/03_Data_Cleaning_Log.md")
    ws.delete_rows(3, ws.max_row)
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=3):
        row[6].alignment = Alignment(wrap_text=False)
    widths = {"A": 38, "B": 18, "C": 9, "D": 9, "E": 9, "F": 9, "G": 70, "H": 22}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    wb.save(WORKBOOK)
    print(f"{len(rows)} columns profiled -> {WORKBOOK.relative_to(ROOT)} [Profiling_Day1]")


if __name__ == "__main__":
    main()
