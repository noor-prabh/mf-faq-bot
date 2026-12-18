import json
import re
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import pdfplumber
import trafilatura
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(ROOT / "sources.csv").fillna("")


def clean(t):
    t = t.replace("\u00a0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def parse_pdf(path):
    pages = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            pages.append({"page_number": i, "text": clean(page.extract_text() or "")})
    return pages


def parse_html(path):
    html = path.read_text(encoding="utf-8", errors="ignore")

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "svg"]):
        tag.decompose()
    fallback = clean(soup.get_text("\n", strip=True))

    try:
        text = trafilatura.extract(
            html, output_format="markdown", include_tables=True, favor_recall=True
        ) or ""
    except Exception:
        text = trafilatura.extract(html, include_tables=True, favor_recall=True) or ""
    text = clean(text)

    method = "trafilatura"
    if len(text) < 800 or len(text) < 0.5 * len(fallback):
        text, method = fallback, "beautifulsoup"
    return [{"page_number": None, "text": text}], method


def pdf_links(path, base_url):
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    links = []
    for a in soup.find_all("a", href=True):
        if ".pdf" in a["href"].lower():
            links.append(urljoin(base_url, a["href"]))
    return list(dict.fromkeys(links))


KEYWORDS = ["exit load", "expense ratio", "lock-in", "riskometer", "benchmark", "minimum"]
keyword_hits = {k: set() for k in KEYWORDS}

records = []
print(f"{'ID':8} {'TYPE':5} {'PAGES':>5} {'CHARS':>8}  NOTE")

for _, row in df.iterrows():
    sid = str(row["Source ID"]).strip()
    pdf_path, html_path = RAW / f"{sid}.pdf", RAW / f"{sid}.html"
    note = ""

    if pdf_path.exists():
        kind, pages = "pdf", parse_pdf(pdf_path)
        total = sum(len(p["text"]) for p in pages)
        if total / max(len(pages), 1) < 200:
            note = "LOW TEXT (may be a scanned PDF)"
    elif html_path.exists():
        kind = "html"
        pages, method = parse_html(html_path)
        total = len(pages[0]["text"])
        note = f"via {method}"
        if total < 1500:
            note += " | THIN PAGE"
        if row["Document type"] in ("Factsheet index", "TER disclosure"):
            links = pdf_links(html_path, row["URL"])
            note += f" | {len(links)} PDF links found"
            for link in links[:6]:
                print(f"{'':8}   link: {link}")
    else:
        print(f"{sid:8} {'-':5} {'-':>5} {'-':>8}  MISSING (no file in data/raw)")
        continue

    for p in pages:
        if not p["text"]:
            continue
        low = p["text"].lower()
        for k in KEYWORDS:
            if k in low:
                keyword_hits[k].add(sid)
        records.append({
            "source_id": sid,
            "document_name": row["Document name"],
            "scheme_name": row["Scheme"],
            "doc_type": row["Document type"],
            "publisher": row["Publisher"],
            "source_url": row["URL"],
            "last_updated": str(row["Publication / last updated"]),
            "page_number": p["page_number"],
            "text": p["text"],
        })

    print(f"{sid:8} {kind:5} {len(pages):>5} {total:>8}  {note}")

with open(OUT / "parsed.jsonl", "w", encoding="utf-8") as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(f"\nSaved {len(records)} text records to data/processed/parsed.jsonl")
print("\nKey facts found in these sources:")
for k, ids in keyword_hits.items():
    print(f"  {k:14} {len(ids):>2} sources: {', '.join(sorted(ids))}")
