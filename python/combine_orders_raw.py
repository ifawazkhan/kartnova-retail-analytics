"""Stack the 48 regional order exports into ONE raw CSV for Excel for Mac Power Query.

Excel for Mac cannot use Get Data > From Folder (it asks for an on-premises gateway),
so this script does only the "combine" step. NO values are cleaned or changed:
every field is copied as text, exactly as in the source file. Added columns:
region, file_month (YYYY-MM of the export) and source_file.

South headers are mapped to the standard names (same mapping as 01_load_raw_data.sql).
raw_data/ is read-only; output: outputs/staging_csv/orders_all_raw.csv (UTF-8 with BOM, CRLF).

Run from the repo root:  .venv/bin/python python/combine_orders_raw.py
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDERS = ROOT / "raw_data" / "orders"
OUT = ROOT / "outputs" / "staging_csv" / "orders_all_raw.csv"

STD_COLS = ["order_id", "line_no", "order_date", "customer_id", "store_code", "channel", "sku",
            "product_name", "quantity", "unit_price", "discount", "shipping_fee", "payment_mode",
            "order_status", "delivery_date", "ship_pincode"]
# South file column order, already expressed in standard names
SOUTH_COLS = ["order_id", "line_no", "order_date", "customer_id", "sku", "product_name", "quantity",
              "unit_price", "discount", "shipping_fee", "store_code", "channel", "payment_mode",
              "order_status", "delivery_date", "ship_pincode"]
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}

REGIONS = {  # folder: (region, delimiter, column order)
    "north": ("North", ",", STD_COLS),
    "south": ("South", ",", SOUTH_COLS),
    "east": ("East", ";", STD_COLS),
    "west": ("West", ",", STD_COLS),
}


def file_month(name):
    if m := re.search(r"(\d{4})-(\d{2})", name):          # orders_north_2025-04.csv
        return f"{m[1]}-{m[2]}"
    if m := re.search(r"_(\d{4})(\d{2})\.csv$", name):     # kn_east_orders_202504.csv
        return f"{m[1]}-{m[2]}"
    m = re.search(r"([A-Z]{3})(\d{4})", name)              # SOUTH_SALES_EXPORT_APR2025.csv
    return f"{m[2]}-{MONTHS[m[1]]:02d}"


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    with open(OUT, "w", encoding="utf-8-sig", newline="") as fo:
        w = csv.writer(fo, lineterminator="\r\n")
        w.writerow(STD_COLS + ["region", "file_month", "source_file"])
        for folder, (region, delim, cols) in REGIONS.items():
            for path in sorted((ORDERS / folder).glob("*.csv")):
                with open(path, encoding="utf-8-sig", newline="") as fi:
                    rows = list(csv.reader(fi, delimiter=delim))[1:]  # skip header
                for r in rows:
                    rec = dict(zip(cols, r))
                    w.writerow([rec.get(c, "") for c in STD_COLS] +
                               [region, file_month(path.name), path.name])
                total += len(rows)
                print(f"{region:5s} {path.name:35s} {len(rows):>5,} rows")
    print(f"\nTotal rows written: {total:,}  ->  {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
