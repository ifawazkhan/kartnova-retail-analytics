"""Convert the three .xlsx sources into header + data-only CSVs for 01_load_raw_data.sql.

raw_data/ is never modified. Output goes to outputs/staging_csv/ as UTF-8 (no BOM), CRLF,
which is what the LOAD DATA statements expect. Values are written as stored in Excel
(no cleaning); real dates are written as ISO yyyy-mm-dd.

Run from the repo root:  .venv/bin/python python/xlsx_to_staging_csv.py
"""
import csv
import datetime as dt
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "staging_csv"

# (source workbook, sheet, header row number, output file, row filter)
JOBS = [
    ("raw_data/customers/crm_customer_master_2026-01-02.xlsx", "CRM_Export", 4,
     "customers_master.csv", None),
    ("raw_data/products/product_catalogue_FY2025-26.xlsx", "Catalogue", 4,
     "product_catalogue.csv", None),
    ("raw_data/reference/regional_sales_targets_FY2025-26.xlsx", "Targets", 4,
     "regional_targets_wide.csv", lambda row: str(row[0]).strip().lower() != "total"),
]


def to_text(value):
    if value is None:
        return ""
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d") if value.time() == dt.time() else value.isoformat(sep=" ")
    if isinstance(value, dt.date):
        return value.isoformat()
    return str(value)


def convert(src, sheet, header_row, out_name, keep):
    ws = openpyxl.load_workbook(ROOT / src, read_only=True, data_only=True)[sheet]
    rows = list(ws.iter_rows(min_row=header_row, values_only=True))
    header, data = rows[0], rows[1:]
    width = max(i for i, h in enumerate(header) if h is not None) + 1
    data = [r[:width] for r in data if any(v not in (None, "") for v in r)]  # drop blank rows
    if keep:
        data = [r for r in data if keep(r)]
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / out_name, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(header[:width])
        w.writerows([to_text(v) for v in r] for r in data)
    print(f"{out_name:30s} {len(data):>6,} data rows  <- {src} [{sheet}]")


if __name__ == "__main__":
    for job in JOBS:
        convert(*job)
