"""
SSGADD scraper — State Street Global Advisors Duration Data
Extracts Option Adjusted Duration from two SSGA ETF fund pages:
  JNK  : SPDR Bloomberg High Yield Bond ETF
  SPIB : SPDR Portfolio Intermediate Term Corporate Bond ETF

Source:
  https://www.ssga.com/us/en/intermediary/etfs/spdr-bloomberg-high-yield-bond-etf-jnk
  https://www.ssga.com/us/en/intermediary/etfs/spdr-portfolio-intermediate-term-corporate-bond-etf-spib

Usage:
  from scraper import fetch_data
  data = fetch_data("downloads")
  # returns {"date": "YYYY-MM-DD", "jnk": float, "spib": float}
"""

import os
import re
import time
from datetime import date, datetime, timedelta

ETF_URLS = {
    "jnk": "https://www.ssga.com/us/en/intermediary/etfs/spdr-bloomberg-high-yield-bond-etf-jnk",
    "spib": "https://www.ssga.com/us/en/intermediary/etfs/spdr-portfolio-intermediate-term-corporate-bond-etf-spib",
}

_STEALTH = """
    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
    Object.defineProperty(navigator, 'plugins',   {get: () => [1, 2, 3, 4, 5]});
    Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
    window.chrome = {runtime: {}};
"""


def _scrape_etf(page, ticker: str, url: str, downloads_dir: str) -> tuple[str, float]:
    """
    Navigate to an SSGA ETF page and extract (as_of_date, option_adjusted_duration).
    Returns (date_str YYYY-MM-DD, oad_float).
    """
    from bs4 import BeautifulSoup

    print(f"[scraper] Loading {ticker.upper()} page...")
    # "commit" just waits for first byte — avoids ERR_ABORTED on pages that redirect mid-load
    try:
        page.goto(url, wait_until="commit", timeout=60_000)
    except Exception:
        page.goto(url, wait_until="load", timeout=90_000)
    time.sleep(4)

    # Dismiss cookie consent / overlay if present
    for btn_text in ["Accept All", "Accept", "Agree", "OK", "I Accept"]:
        try:
            page.get_by_role("button", name=re.compile(btn_text, re.I)).click(timeout=3_000)
            time.sleep(1)
            break
        except Exception:
            pass

    # Wait for Option Adjusted Duration to appear on the page
    try:
        page.wait_for_selector("text=Option Adjusted Duration", timeout=40_000)
    except Exception:
        page.screenshot(
            path=os.path.join(downloads_dir, f"debug_{ticker}_failed.png"),
            full_page=True,
        )
        raise RuntimeError(
            f"[scraper] 'Option Adjusted Duration' not visible on {ticker.upper()} page — "
            f"see debug_{ticker}_failed.png"
        )

    page.screenshot(
        path=os.path.join(downloads_dir, f"debug_{ticker}_loaded.png"),
        full_page=True,
    )

    html = page.content()
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    # ── Extract OAD value ──────────────────────────────────────────────────────
    # Pattern: "Option Adjusted Duration   3.22" or "Option Adjusted Duration 3.22 yrs"
    oad_match = re.search(
        r"Option\s+Adjusted\s+Duration[^0-9\-]*(-?\d+\.\d+)", text
    )
    if not oad_match:
        raise RuntimeError(
            f"[scraper] Cannot parse Option Adjusted Duration value for {ticker.upper()}"
        )
    oad_value = float(oad_match.group(1))
    print(f"[scraper] {ticker.upper()} OAD = {oad_value}")

    # ── Extract as-of date ─────────────────────────────────────────────────────
    # Prefer the "As of" date that appears near "Fund Characteristics"
    as_of_date = None

    fc_match = re.search(
        r"Fund\s+Characteristics.*?[Aa]s\s+[Oo]f\s+(\d{1,2}/\d{1,2}/\d{4})",
        text, re.DOTALL
    )
    if fc_match:
        as_of_date = datetime.strptime(fc_match.group(1), "%m/%d/%Y").strftime("%Y-%m-%d")
    else:
        # Fallback: any "As of MM/DD/YYYY" on the page
        any_match = re.search(r"[Aa]s\s+[Oo]f\s+(\d{1,2}/\d{1,2}/\d{4})", text)
        if any_match:
            as_of_date = datetime.strptime(any_match.group(1), "%m/%d/%Y").strftime("%Y-%m-%d")

    if as_of_date is None:
        # Last resort: previous business day
        as_of_date = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
        print(f"[scraper] Warning: could not parse as-of date for {ticker.upper()}, using {as_of_date}")

    print(f"[scraper] {ticker.upper()} as of: {as_of_date}")
    return as_of_date, oad_value


def fetch_data(downloads_dir: str = "downloads") -> dict:
    """
    Scrape Option Adjusted Duration for JNK and SPIB from SSGA pages.

    Returns:
        {
            "date":  "YYYY-MM-DD",   # as-of date (most recent of the two pages)
            "jnk":   float,          # JNK OAD value
            "spib":  float,          # SPIB OAD value
        }
    """
    from playwright.sync_api import sync_playwright

    os.makedirs(downloads_dir, exist_ok=True)

    results = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        ctx = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1920, "height": 1080},
        )
        ctx.add_init_script(_STEALTH)
        page = ctx.new_page()

        for ticker, url in ETF_URLS.items():
            as_of, oad = _scrape_etf(page, ticker, url, downloads_dir)
            results[ticker] = {"date": as_of, "value": oad}

        browser.close()

    # Use the most recent as-of date between the two ETFs
    as_of_date = max(results["jnk"]["date"], results["spib"]["date"])
    if results["jnk"]["date"] != results["spib"]["date"]:
        print(
            f"[scraper] Warning: JNK as-of {results['jnk']['date']} "
            f"vs SPIB as-of {results['spib']['date']} — using {as_of_date}"
        )

    return {
        "date": as_of_date,
        "jnk":  results["jnk"]["value"],
        "spib": results["spib"]["value"],
    }


if __name__ == "__main__":
    data = fetch_data()
    print(data)
