import csv
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}

df = pd.read_csv(ROOT / "sources.csv")
report = []

for _, row in df.iterrows():
    sid = str(row["Source ID"]).strip()
    url = str(row["URL"]).strip()
    status, kind, size, note = "FAILED", "", 0, ""

    for attempt in range(2):
        try:
            r = requests.get(url, headers=HEADERS, timeout=45, allow_redirects=True)
            r.raise_for_status()
            is_pdf = (
                r.content[:5] == b"%PDF-"
                or "pdf" in r.headers.get("Content-Type", "").lower()
            )
            if is_pdf:
                kind = "pdf"
                (RAW_DIR / f"{sid}.pdf").write_bytes(r.content)
                size = len(r.content)
            else:
                kind = "html"
                (RAW_DIR / f"{sid}.html").write_bytes(r.content)
                text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
                size = len(text)
                if size < 1500:
                    note = "THIN PAGE (maybe loads content with JavaScript)"
            status = "OK"
            break
        except Exception as e:
            note = str(e)[:120]
            time.sleep(2)

    unit = "bytes" if kind == "pdf" else "text chars"
    print(f"{sid:8} {status:7} {kind:5} {size:>9} {unit:10} {note}")
    report.append([sid, status, kind, size, url, note])

with open(RAW_DIR / "download_report.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["source_id", "status", "type", "size", "url", "note"])
    w.writerows(report)

ok = sum(1 for r in report if r[1] == "OK")
print(f"\nDone: {ok} of {len(report)} downloaded.")
