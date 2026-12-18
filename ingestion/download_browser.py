import time
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"

df = pd.read_csv(ROOT / "sources.csv")

# Only fetch sources that don't already have a file saved
todo = []
for _, row in df.iterrows():
    sid = str(row["Source ID"]).strip()
    if not (RAW_DIR / f"{sid}.pdf").exists() and not (RAW_DIR / f"{sid}.html").exists():
        todo.append((sid, str(row["URL"]).strip()))

print(f"{len(todo)} sources to fetch with the browser\n")

with sync_playwright() as p:
    # A browser window will pop up briefly. That is normal. Don't close it.
    browser = p.chromium.launch(headless=False)
    context = browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0 Safari/537.36"
        ),
        viewport={"width": 1280, "height": 900},
        locale="en-IN",
    )
    page = context.new_page()

    for sid, url in todo:
        status, size, note = "FAILED", 0, ""
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(6000)  # let JavaScript content appear
            page.mouse.wheel(0, 4000)    # scroll to trigger lazy content
            page.wait_for_timeout(2000)
            html = page.content()
            text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
            size = len(text)
            code = resp.status if resp else "?"
            if code != 200:
                note = f"HTTP {code}"
            elif size < 1500:
                note = "THIN PAGE"
                (RAW_DIR / f"{sid}.html").write_text(html, encoding="utf-8")
            else:
                (RAW_DIR / f"{sid}.html").write_text(html, encoding="utf-8")
                status = "OK"
        except Exception as e:
            note = str(e)[:120]
        print(f"{sid:8} {status:7} {size:>9} text chars  {note}")
        time.sleep(2)

    browser.close()
