import json, os, re
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(".env"))
chunks = [json.loads(l) for l in open("data/processed/chunks.jsonl", encoding="utf-8") if l.strip()]

def show(title, pred, max_hits=6):
    hits = [c for c in chunks if pred(c)]
    print(f"\n=== {title} ({len(hits)} matches) ===")
    for c in hits[:max_hits]:
        flat = re.sub(r"\s+", " ", c["text"]).strip()
        print(f"  {c['chunk_id']} | {c['source_id']} | {c['scheme_name']} | {c['doc_type']}")
        print(f"    {flat[:220]}")

show(
    "ELSS lock-in",
    lambda c: c["scheme_name"].startswith("HDFC ELSS")
    and re.search(r"lock[\s-]*in", c["text"], re.I),
)

show(
    "Mid Cap exit load (with % / Nil / year)",
    lambda c: c["scheme_name"] == "HDFC Mid Cap Fund"
    and re.search(r"exit\s*load", c["text"], re.I)
    and re.search(r"(%|nil|1\s*year|redemption|switch)", c["text"], re.I)
    and c["doc_type"] in ("Scheme overview", "Factsheet index", "KIM"),
    max_hits=6,
)

show(
    "Mid Cap minimum SIP",
    lambda c: c["scheme_name"] == "HDFC Mid Cap Fund"
    and re.search(r"\bsip\b", c["text"], re.I)
    and re.search(r"(?:₹|rs\.?|inr)\s*\d+|\bminimum\b", c["text"], re.I)
    and c["doc_type"] in ("Scheme overview", "Factsheet index", "KIM"),
    max_hits=5,
)

show(
    "Flexi Cap benchmark / riskometer",
    lambda c: c["scheme_name"] == "HDFC Flexi Cap Fund"
    and re.search(r"(benchmark|riskometer|nifty\s*500)", c["text"], re.I)
    and c["doc_type"] in ("Scheme overview", "Factsheet index"),
    max_hits=5,
)

show(
    "Capital gains statement",
    lambda c: c["source_id"] in ("SRC-11", "SRC-12", "SRC-19", "SRC-20")
    and re.search(r"capital\s*gain", c["text"], re.I),
    max_hits=5,
)

print("\n=== Available Gemini Flash models on your API key ===")
try:
    from google import genai
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", "").strip())
    for m in client.models.list():
        name = getattr(m, "name", "")
        if "flash" in name.lower():
            print(" ", name)
except Exception as e:
    print("  (could not list models):", str(e)[:160])
