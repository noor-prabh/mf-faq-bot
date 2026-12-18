import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

IN_PATH = Path("data/processed/parsed.jsonl")
OUT_PATH = Path("data/processed/chunks.jsonl")

MAX_CHARS = 1000
OVERLAP = 150

def norm(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).replace("–", "-").replace("—", "-")).strip().lower()

def chunk_text(text: str, max_chars: int = MAX_CHARS, overlap: int = OVERLAP) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text.replace("\r\n", "\n"))
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            cut = -1
            for sep in ("\n\n", "\n", ". ", " "):
                pos = text.rfind(sep, start + int(max_chars * 0.5), end)
                if pos != -1:
                    cut = pos + len(sep)
                    break
            if cut != -1:
                end = cut
        piece = text[start:end].strip()
        if len(piece) >= 40:
            chunks.append(piece)
        if end >= n:
            break
        start = max(end - overlap, start + 1)
    return chunks

records = [json.loads(line) for line in IN_PATH.open(encoding="utf-8") if line.strip()]

# Reuse exact canonical scheme names from SRC-01..SRC-04
canon = {}
for r in records:
    if r.get("source_id") in ("SRC-01", "SRC-02", "SRC-03", "SRC-04") and r.get("scheme_name"):
        canon[norm(r["scheme_name"])] = r["scheme_name"]

SRC09_PAGE_MAP = {
    7: canon.get(norm("HDFC Flexi Cap Fund"), "HDFC Flexi Cap Fund"),
    8: canon.get(norm("HDFC Flexi Cap Fund"), "HDFC Flexi Cap Fund"),
    11: canon.get(norm("HDFC Large Cap Fund"), "HDFC Large Cap Fund"),
    12: canon.get(norm("HDFC Large Cap Fund"), "HDFC Large Cap Fund"),
    13: canon.get(norm("HDFC Mid Cap Fund"), "HDFC Mid Cap Fund"),
    14: canon.get(norm("HDFC Mid Cap Fund"), "HDFC Mid Cap Fund"),
    69: canon.get(norm("HDFC ELSS - Tax Saver Fund"), "HDFC ELSS – Tax Saver Fund"),
    70: canon.get(norm("HDFC ELSS - Tax Saver Fund"), "HDFC ELSS – Tax Saver Fund"),
}

chunks_out = []
per_src = Counter()
skipped_s09 = 0

for r in records:
    sid = r.get("source_id", "")
    page = int(r.get("page_number") or 1)
    scheme_name = r.get("scheme_name", "General")

    if sid == "SRC-09":
        if page not in SRC09_PAGE_MAP:
            skipped_s09 += 1
            continue
        scheme_name = SRC09_PAGE_MAP[page]

    for piece in chunk_text(r.get("text", "")):
        per_src[sid] += 1
        chunks_out.append({
            "chunk_id": f"{sid}_c{per_src[sid]:03d}",
            "source_id": sid,
            "document_name": r.get("document_name", ""),
            "scheme_name": scheme_name,
            "doc_type": r.get("doc_type", ""),
            "publisher": r.get("publisher", ""),
            "source_url": r.get("source_url", ""),
            "last_updated": r.get("last_updated", ""),
            "page_number": page,
            "text": piece,
        })

with OUT_PATH.open("w", encoding="utf-8") as f:
    for c in chunks_out:
        f.write(json.dumps(c, ensure_ascii=False) + "\n")

print(f"Saved {len(chunks_out)} chunks to {OUT_PATH} (dropped {skipped_s09} irrelevant SRC-09 pages)")

print("\n=== Chunks per scheme_name ===")
for k, v in Counter(c["scheme_name"] for c in chunks_out).items():
    print(f"  {k!r}: {v}")

print("\n=== Chunks per Source ID ===")
for i in range(1, 22):
    sid = f"SRC-{i:02d}"
    print(f"  {sid}: {per_src[sid]}")

print("\n=== requirements.txt ===")
req = Path("requirements.txt")
print(req.read_text(encoding="utf-8").strip() if req.exists() else "(missing)")

print("\n=== test_gemini.py (keys redacted) ===")
tg = Path("test_gemini.py")
if tg.exists():
    txt = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "[REDACTED_KEY]", tg.read_text(encoding="utf-8"))
    print(txt.strip())
else:
    print("(missing)")

print("\n=== Installed packages check ===")
pkgs = ["google.genai", "google.generativeai", "numpy", "faiss", "chromadb", "streamlit", "gradio", "dotenv"]
for p in pkgs:
    print(f"  {p}: {'OK' if importlib.util.find_spec(p) else 'not installed'}")
