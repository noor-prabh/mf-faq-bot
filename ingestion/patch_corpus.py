import io
import json
import re
import shutil
from collections import Counter
from pathlib import Path
import pandas as pd

JSONL_PATH = Path("data/processed/parsed.jsonl")
BACKUP_PATH = Path("data/processed/parsed.jsonl.bak")
TER_PATH = Path("data/raw/HDFCMF_SCHEMES_TER_16-12-2026 (2).xls")

def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).replace("–", "-").replace("—", "-")).strip().lower()

def fmt_pct(val) -> str:
    if pd.isna(val):
        return "0.00%"
    try:
        return f"{float(val):.2f}%"
    except Exception:
        return str(val).strip()

# 1. Backup existing parsed.jsonl
shutil.copy2(JSONL_PATH, BACKUP_PATH)
records = [json.loads(line) for line in JSONL_PATH.open(encoding="utf-8") if line.strip()]

# Detect canonical scheme names & SRC-10 URL from existing records
scheme_lookup = {}
src10_url = "https://www.hdfcfund.com/statutory-disclosure/total-expense-ratio-of-mutual-fund-schemes/reports"
for r in records:
    if r.get("source_id") in ("SRC-01", "SRC-02", "SRC-03", "SRC-04") and r.get("scheme_name"):
        scheme_lookup[norm(r["scheme_name"])] = r["scheme_name"]
    if r.get("source_id") == "SRC-10" and r.get("source_url"):
        src10_url = r["source_url"]

TARGET_EXACT = {
    norm("HDFC Large Cap Fund"): scheme_lookup.get(norm("HDFC Large Cap Fund"), "HDFC Large Cap Fund"),
    norm("HDFC Flexi Cap Fund"): scheme_lookup.get(norm("HDFC Flexi Cap Fund"), "HDFC Flexi Cap Fund"),
    norm("HDFC Mid Cap Fund"): scheme_lookup.get(norm("HDFC Mid Cap Fund"), "HDFC Mid Cap Fund"),
    norm("HDFC ELSS - Tax Saver Fund"): scheme_lookup.get(norm("HDFC ELSS - Tax Saver Fund"), "HDFC ELSS – Tax Saver Fund"),
}

# 2. Parse latest TER row per exact target scheme
df = pd.read_excel(io.BytesIO(TER_PATH.read_bytes()), engine="openpyxl", header=None)
df["__scheme_norm"] = df[0].apply(norm)
df["__date_dt"] = pd.to_datetime(df[2], format="%d-%b-%Y", errors="coerce")

new_src10 = []
for key, canonical_name in TARGET_EXACT.items():
    sub = df[(df["__scheme_norm"] == key) & df["__date_dt"].notna()].sort_values("__date_dt", ascending=False)
    if sub.empty:
        print(f"WARNING: No TER row found for {canonical_name}")
        continue
    row = sub.iloc[0]
    date_str = str(row[2]).strip()
    nsdl_code = str(row[1]).strip()

    text = (
        f"HDFC AMC Total Expense Ratio (TER) disclosure as of {date_str} for {canonical_name} "
        f"(NSDL Scheme Code: {nsdl_code}). "
        f"Direct Plan Total TER is {fmt_pct(row[12])} "
        f"(Base Expense Ratio: {fmt_pct(row[8])}, Brokerage Cost: {fmt_pct(row[9])}, "
        f"Transaction Cost: {fmt_pct(row[10])}, Statutory Levies including GST: {fmt_pct(row[11])}). "
        f"Regular Plan Total TER is {fmt_pct(row[7])} "
        f"(Base Expense Ratio: {fmt_pct(row[3])}, Brokerage Cost: {fmt_pct(row[4])}, "
        f"Transaction Cost: {fmt_pct(row[5])}, Statutory Levies including GST: {fmt_pct(row[6])}). "
        f"Note: Expense ratios can change daily; verify the latest official TER report."
    )

    new_src10.append({
        "source_id": "SRC-10",
        "document_name": f"HDFC TER Report ({date_str})",
        "scheme_name": canonical_name,
        "doc_type": "TER disclosure",
        "publisher": "HDFC AMC",
        "source_url": src10_url,
        "last_updated": date_str,
        "page_number": 1,
        "text": text,
    })

# 3. Rebuild records: drop old SRC-10, clean SRC-21 nav lines
cleaned = []
removed_src10 = 0
noise_phrases = [
    "Entering text into the form field will trigger a list of options",
    "Trending Searches",
    "Invest / Login",
]

for r in records:
    sid = r.get("source_id")
    if sid == "SRC-10":
        removed_src10 += 1
        continue
    if sid == "SRC-21":
        lines = [
            ln.strip() for ln in r.get("text", "").splitlines()
            if ln.strip() and not any(p.lower() in ln.lower() for p in noise_phrases)
        ]
        r["text"] = "\n".join(lines)
    cleaned.append(r)

cleaned.extend(new_src10)

# 4. Write patched parsed.jsonl
with JSONL_PATH.open("w", encoding="utf-8") as f:
    for rec in cleaned:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

print(f"Backup saved: {BACKUP_PATH}")
print(f"Removed {removed_src10} old SRC-10 record(s), added {len(new_src10)} clean TER record(s).")
print(f"Total records now: {len(cleaned)}\n")

print("--- Sample new SRC-10 record ---")
if new_src10:
    print(new_src10[0]["text"])

print("\n--- Cleaned SRC-21 start ---")
for r in cleaned:
    if r["source_id"] == "SRC-21":
        print(r["text"][:220])
        break

print("\n--- Record count & text length per Source ID ---")
counts = Counter(r["source_id"] for r in cleaned)
lengths = {}
for r in cleaned:
    lengths[r["source_id"]] = lengths.get(r["source_id"], 0) + len(r.get("text", ""))

for i in range(1, 22):
    sid = f"SRC-{i:02d}"
    flag = "  <-- MISSING/LOW" if counts[sid] == 0 or lengths[sid] < 100 else ""
    print(f"{sid}: {counts[sid]:3d} record(s) | {lengths[sid]:7d} chars{flag}")
