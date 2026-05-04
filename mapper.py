"""
SSGADD mapper — State Street Global Advisors Duration Data
Frequency : Daily (business days)

Scraped data format (from scraper.fetch_data):
  {
    "date": "YYYY-MM-DD",
    "jnk":  float,   # Option Adjusted Duration — JNK
    "spib": float,   # Option Adjusted Duration — SPIB
  }

Output format (AfricaAI 2-header-row):
  Row 0 : codes        [None, "SSGADD.SPDRBBG...", "SSGADD.SPDRPORTFOLIO..."]
  Row 1 : descriptions [None, "SPDR BBG Barclays ...", "SPDR Portfolio ..."]
  Row 2+: data         ["YYYY-MM-DD", jnk_float, spib_float]  ascending by date
"""

import os
import pandas as pd

COLUMN_HEADERS = {
    "codes": [
        None,
        "SSGADD.SPDRBBGBARCLAYSHIGHYIELDBONDETF.OPTADJDURATION.B",
        "SSGADD.SPDRPORTFOLIOINTERMEDIATETERMCORPORATEBONDETF.OPTADJDURATION.B",
    ],
    "descriptions": [
        None,
        "SPDR BBG Barclays High Yield Bond ETF",
        "SPDR Portfolio Intermediate Term Corporate Bond ETF",
    ],
}


def map_to_output(scraped: dict, existing_path: str = None) -> pd.DataFrame:
    """
    Build the full output DataFrame by appending the scraped row to existing data.

    scraped       : {"date": "YYYY-MM-DD", "jnk": float, "spib": float}
    existing_path : path to the most recent DATA xlsx (optional)

    Returns AfricaAI 2-header-row DataFrame.
    """
    existing_rows = []

    if existing_path and os.path.exists(existing_path):
        ex = pd.read_excel(existing_path, header=None)
        # Rows 0-1 are headers; data starts at row 2
        for i in range(2, len(ex)):
            row = ex.iloc[i]
            d = str(row[0]).strip()
            if d in ("nan", "None", ""):
                continue
            try:
                v1 = float(row[1]) if str(row[1]) not in ("nan", "None", "") else None
                v2 = float(row[2]) if str(row[2]) not in ("nan", "None", "") else None
            except (ValueError, TypeError):
                v1, v2 = None, None
            existing_rows.append([d, v1, v2])

        print(f"[mapper] Loaded {len(existing_rows)} existing rows from {os.path.basename(existing_path)}")

    # Append scraped row if date not already present
    dates_present = {r[0] for r in existing_rows}
    if scraped["date"] not in dates_present:
        existing_rows.append([scraped["date"], scraped["jnk"], scraped["spib"]])
        print(f"[mapper] Appended new row: {scraped['date']}")
    else:
        print(f"[mapper] Date {scraped['date']} already present — no row added")

    # Sort ascending by date
    existing_rows.sort(key=lambda r: r[0])

    output_rows = [COLUMN_HEADERS["codes"], COLUMN_HEADERS["descriptions"]] + existing_rows
    return pd.DataFrame(output_rows)


def build_metadata_rows() -> list[dict]:
    """Return metadata rows for the META xlsx file."""
    codes = COLUMN_HEADERS["codes"][1:]
    descs = COLUMN_HEADERS["descriptions"][1:]
    meta = []
    for code, desc in zip(codes, descs):
        meta.append(
            {
                "CODE": code,
                "DESCRIPTION": desc,
                "DATASET": "SSGADD",
                "SOURCE": "State Street Global Advisors (SSGA)",
                "FREQUENCY": "Daily",
                "UNIT": "Years",
                "NEXT_RELEASE_DATE": "",
            }
        )
    return meta
