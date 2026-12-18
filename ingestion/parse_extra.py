import json
import re
from pathlib import Path

import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed" / "parsed.jsonl"

df = pd.read_csv(ROOT / "sources.csv").fillna("")
rows = {str(r["Source ID"]).strip(): r for _, r in df.iterrows()}

records = [json.loads(l) for l in open(OUT, encoding="utf-8")]
records = [r for r in records if not r.get("extra")]  # safe to re-run


def clean(t):
    t = t.replace("\u00a0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


counts = {"Large Cap": 0, "Flexi Cap": 0, "Mid Cap": 0, "Tax Saver": 0}
added = 0

for pdf_path in sorted((ROOT / "data" / "raw").glob("SRC-*_*.pdf")):
    sid = pdf_path.stem.split("_")[0]
    row = rows[sid]
    print("Reading", pdf_path.name)
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = clean(page.extract_text() or "")
            if not text:
                continue
            for k in counts:
                if k.lower() in text.lower():
                    counts[k] += 1
            records.append({
                "source_id": sid,
                "document_name": row["Document name"],
                "scheme_name": row["Scheme"],
                "doc_type": row["Document type"],
                "publisher": row["Publisher"],
                "source_url": row["URL"],
                "last_updated": str(row["Publication / last updated"]),
                "page_number": i,
                "text": text,
                "extra": True,
            })
            added += 1

with open(OUT, "w", encoding="utf-8") as f:
    for r in records:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(f"\nAdded {added} factsheet pages. Total records now: {len(records)}")
print("Factsheet pages mentioning each scheme:", counts)
