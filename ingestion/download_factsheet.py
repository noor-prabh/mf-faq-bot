from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

df = pd.read_csv(ROOT / "sources.csv")
base = df.loc[df["Source ID"] == "SRC-09", "URL"].iloc[0]
soup = BeautifulSoup((RAW / "SRC-09.html").read_text(encoding="utf-8", errors="ignore"), "html.parser")

cands = []
for a in soup.find_all("a", href=True):
    link = urljoin(base, a["href"])
    low = link.lower()
    if ".pdf" in low and "factsheet" in low and "index" not in low:
        cands.append(link)

if not cands:
    print("No factsheet link found in SRC-09.html")
    raise SystemExit

url = cands[0]
print("Downloading:", url.split("?")[0])

headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}
try:
    r = requests.get(url, headers=headers, timeout=90)
    r.raise_for_status()
    if r.content[:5] != b"%PDF-":
        print("Got something that is not a PDF.")
    else:
        (RAW / "SRC-09_factsheet.pdf").write_bytes(r.content)
        print(f"Saved SRC-09_factsheet.pdf ({len(r.content)/1_000_000:.1f} MB)")
except Exception as e:
    print("FAILED:", str(e)[:200])
