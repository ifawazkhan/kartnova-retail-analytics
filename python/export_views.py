"""Export the five vw_* views to outputs/cleaned_data/<view>.csv for Excel and Power BI.

Uses the mysql command-line client with the saved login path (no password in code):
    mysql_config_editor set --login-path=kartnova --host=localhost --user=root --password
Run from the repo root:  .venv/bin/python python/export_views.py
"""
import csv
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "cleaned_data"
MYSQL = "/usr/local/mysql/bin/mysql"
VIEWS = ["vw_sales_lines", "vw_region_month_target", "vw_returns_detail", "vw_customer_summary", "vw_kpi_headline"]


def export(view):
    # --batch = tab-separated, header in row 1; --raw = no escaping of special characters
    result = subprocess.run(
        [MYSQL, "--login-path=kartnova", "--batch", "--raw", "kartnova", "-e", f"SELECT * FROM {view}"],
        capture_output=True, text=True, check=True)
    rows = [line.split("\t") for line in result.stdout.rstrip("\n").split("\n")]
    rows = [["" if v == "NULL" else v for v in r] for r in rows]     # NULL -> empty cell
    with open(OUT / f"{view}.csv", "w", encoding="utf-8-sig", newline="") as f:   # BOM so Excel shows ₹ / names right
        csv.writer(f).writerows(rows)
    print(f"{view:26s} {len(rows) - 1:>6,} rows")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for v in VIEWS:
        export(v)
