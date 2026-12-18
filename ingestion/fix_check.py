import json, re
from pathlib import Path

jsonl_path = Path("data/processed/parsed.jsonl")
records = [json.loads(line) for line in jsonl_path.open()]

print("1. parsed.jsonl keys:", list(records[0].keys()))
print("   Total records:", len(records))

print("\n2. Checking SRC-04 & SRC-07 for ELSS lock-in:")
for r in records:
    sid = r.get("source_id") or r.get("id") or ""
    if sid in ("SRC-04", "SRC-07"):
        text = r.get("text") or r.get("content") or ""
        matches = [line.strip() for line in text.splitlines() if re.search(r"lock|80c|3\s*year", line, re.I)]
        print(f"   {sid}: {len(matches)} matches")
        for m in matches[:5]:
            print("    ->", m[:140])

print("\n3. Testing TER .xls file:")
xls_path = Path("data/raw/HDFCMF_SCHEMES_TER_16-12-2026 (2).xls")
try:
    import pandas as pd
    try:
        df = pd.read_excel(xls_path)
    except Exception:
        df = pd.read_html(xls_path)[0]
    schemes = ["Large Cap", "Flexi Cap", "Mid Cap", "ELSS"]
    mask = df.apply(lambda row: row.astype(str).str.contains("|".join(schemes), case=False, na=False).any(), axis=1)
    print(f"   Loaded TER table ({len(df)} rows). Matching rows: {mask.sum()}")
    print(df[mask].head(10).to_string(index=False))
except Exception as e:
    print("   Need a parser package or different format:", e)
