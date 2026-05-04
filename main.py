"""
SSGADD main — State Street Global Advisors Duration Data pipeline

Scrapes Option Adjusted Duration for JNK and SPIB from SSGA fund pages,
appends to existing historical data, and saves output files.

Output (relative to SSGADD/):
  output/SSGADD_DATA_YYYYMMDD.xlsx
  output/SSGADD_META_YYYYMMDD.xlsx
  output/SSGADD_YYYYMMDD.ZIP

Usage:
  cd SSGADD
  python main.py
"""

import os
import glob
import zipfile
from datetime import date, datetime, timedelta

import openpyxl
import pandas as pd

import scraper
import mapper

OUTPUT_DIR = "output"
DOWNLOADS_DIR = "downloads"
OUTPUT_PREFIX = "SSGADD"


def _datestamp() -> str:
    return date.today().strftime("%Y%m%d")


def _apply_number_format(filepath: str) -> None:
    """Apply decimal number format to all numeric data cells (rows 3+, col 2+)."""
    wb = openpyxl.load_workbook(filepath)
    ws = wb.active
    for row in ws.iter_rows(min_row=3, min_col=2):
        for cell in row:
            if isinstance(cell.value, (int, float)):
                cell.number_format = "#,##0.##"
    wb.save(filepath)


def _find_existing_data() -> str | None:
    """Return path to the most recent SSGADD_DATA_*.xlsx in output/, or None."""
    pattern = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_DATA_*.xlsx")
    files = sorted(glob.glob(pattern))
    return files[-1] if files else None


def _save_data(df: pd.DataFrame, datestamp: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_DATA_{datestamp}.xlsx")
    df.to_excel(filepath, index=False, header=False)
    _apply_number_format(filepath)
    print(f"[main] DATA saved: {filepath}")
    return filepath


def _save_metadata(datestamp: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filepath = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_META_{datestamp}.xlsx")
    # Next release: next business day
    today = date.today()
    next_day = today + timedelta(days=1)
    while next_day.weekday() >= 5:   # skip Saturday (5) and Sunday (6)
        next_day += timedelta(days=1)
    next_release = next_day.strftime("%Y-%m-%dT00:00:00")

    rows = mapper.build_metadata_rows()
    for row in rows:
        row["NEXT_RELEASE_DATE"] = next_release
    pd.DataFrame(rows).to_excel(filepath, index=False)
    print(f"[main] META saved: {filepath}")
    return filepath


def _create_zip(data_path: str, meta_path: str, datestamp: str) -> str:
    zip_path = os.path.join(OUTPUT_DIR, f"{OUTPUT_PREFIX}_{datestamp}.ZIP")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(data_path, arcname=os.path.basename(data_path))
        zf.write(meta_path, arcname=os.path.basename(meta_path))
    print(f"[main] ZIP created: {zip_path}")
    return zip_path


def run() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)

    # Find existing historical data to append to
    existing_path = _find_existing_data()
    if existing_path:
        print(f"[main] Found existing data: {existing_path}")
    else:
        print("[main] No existing data found — starting fresh")

    print("[main] Step 1: Scraping OAD values from SSGA...")
    scraped = scraper.fetch_data(downloads_dir=DOWNLOADS_DIR)
    print(f"[main] Scraped: date={scraped['date']}  JNK={scraped['jnk']}  SPIB={scraped['spib']}")

    print("[main] Step 2: Building output dataset...")
    out_df = mapper.map_to_output(scraped, existing_path=existing_path)
    data_rows = out_df.shape[0] - 2
    print(f"[main] Output: {data_rows} data rows, latest: {out_df.iloc[-1, 0]}")

    print("[main] Step 3: Saving files...")
    datestamp = _datestamp()
    data_path = _save_data(out_df, datestamp)
    meta_path = _save_metadata(datestamp)
    _create_zip(data_path, meta_path, datestamp)

    print("[main] Done.")


if __name__ == "__main__":
    run()
