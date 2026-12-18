import json, re
from pathlib import Path

print("=== requirements.txt ===")
req = Path("requirements.txt")
print(req.read_text(encoding="utf-8") if req.exists() else "(missing)")

print("\n=== test_gemini.py ===")
tg = Path("test_gemini.py")
print(tg.read_text(encoding="utf-8") if tg.exists() else "(missing)")

print("\n=== SRC-09 matched pages (13) ===")
recs = [json.loads(l) for l in open("data/processed/parsed.jsonl", encoding="utf-8") if l.strip()]
pat = re.compile(r"hdfc\s+(large\s+cap|flexi\s+cap|mid[\s-]+cap|elss)", re.I)
for r in recs:
    if r.get("source_id") == "SRC-09":
        text = r.get("text", "")
        if pat.search(text):
            hits = sorted(set(m.group(0).lower() for m in pat.finditer(text)))
            first_line = " | ".join(ln.strip() for ln in text.splitlines() if ln.strip())[:100]
            print(f"Page {r['page_number']:3d} | {len(text):5d} chars | hits={hits} | {first_line}")
