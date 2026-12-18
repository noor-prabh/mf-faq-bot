import json, re
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
recs = [json.loads(l) for l in open(ROOT / "data/processed/parsed.jsonl", encoding="utf-8")]
df = pd.read_csv(ROOT / "sources.csv")

def text(sid):
    return "\n".join(r["text"] for r in recs if r["source_id"] == sid and not r.get("extra"))

print("===== SRC-10: PDF links on the page =====")
base = df.loc[df["Source ID"] == "SRC-10", "URL"].iloc[0]
soup = BeautifulSoup((ROOT / "data/raw/SRC-10.html").read_text(encoding="utf-8", errors="ignore"), "html.parser")
for a in soup.find_all("a", href=True):
    if ".pdf" in a["href"].lower():
        print(urljoin(base, a["href"]).split("?")[0], "| label:", a.get_text(" ", strip=True)[:80])

print("\n===== SRC-10: last 1200 characters of text =====")
print(text("SRC-10")[-1200:])

print("\n===== SRC-21: full text =====")
print(text("SRC-21"))

print("\n===== SRC-07 (ELSS KIM): lines mentioning lock =====")
for r in recs:
    if r["source_id"] == "SRC-07":
        for line in r["text"].splitlines():
            clean = line.lower()
            for ch in "\u2010\u2011\u2012\u2013\u00ad":
                clean = clean.replace(ch, "-")
            if "lock" in clean:
                print(f"page {r['page_number']}: {line[:200]}")
