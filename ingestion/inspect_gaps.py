import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
recs = [json.loads(l) for l in open(ROOT / "data/processed/parsed.jsonl", encoding="utf-8")]

def show(sid, n=700):
    for r in recs:
        if r["source_id"] == sid:
            print(f"\n===== {sid} ({r['doc_type']}): first {n} characters =====")
            print(r["text"][:n])
            return

for s in ["SRC-10", "SRC-11", "SRC-21"]:
    show(s)

print("\n===== SRC-07 (ELSS KIM): lines mentioning 'lock' =====")
for r in recs:
    if r["source_id"] == "SRC-07":
        for line in r["text"].splitlines():
            if "lock" in line.lower():
                print(f"page {r['page_number']}: {line[:200]}")

print("\n===== Publication dates from sources.csv =====")
seen = set()
for r in recs:
    if r["source_id"] not in seen:
        seen.add(r["source_id"])
        print(r["source_id"], "|", r["last_updated"] or "(BLANK)")
