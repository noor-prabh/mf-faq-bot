import csv
import json
import os
import re
import time
from pathlib import Path
from typing import Literal

import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DB_PATH = ROOT / "vector_store"
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.jsonl"
SOURCES_CSV = ROOT / "sources.csv"
COLLECTION_NAME = "mf_faq_corpus"
EMBED_MODEL = "all-MiniLM-L6-v2"
SNAPSHOT_DATE = "18 Dec 2026"

# Distinct active models — gemini-2.5-flash omitted since it routes to 3.5-flash-lite
MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
    "gemini-2.5-flash-lite",
]

SCHEME_PATTERNS = {
    "HDFC Large Cap Fund": r"\blarge[\s-]+cap\b",
    "HDFC Flexi Cap Fund": r"\bflexi[\s-]+cap\b",
    "HDFC Mid Cap Fund": r"\bmid[\s-]*cap\b",
    "HDFC ELSS – Tax Saver Fund": r"\b(elss|tax[\s-]+saver)\b",
}

OUT_OF_SCOPE_PATTERNS = [
    r"\b(sbi|icici|axis|mirae|nippon|parag\s*parikh|ppfas|quant|kotak|uti|dsp|tata|motilal|canara|bandhan|edelweiss|hsbc|invesco|pgim|franklin|sundaram|lic\s*mf|baroda)\b",
    r"\blarge\s*(?:&|and)\s*mid\s*cap\b",
    r"\b(small[\s-]*cap|multi[\s-]*cap|balanced\s*advantage|hybrid|liquid\s*fund|overnight|arbitrage|gilt|corporate\s*bond|focused\s*fund|dividend\s*yield|infra|infrastructure|pharma|banking|nifty\s*50|sensex|index\s*fund|retirement\s*fund|children.?s\s*gift|child\s*fund|fof|fund\s*of\s*funds)\b",
]

PII_PATTERNS = [
    ("PAN number", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")),
    ("Aadhaar number", re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("phone number", re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")),
    ("email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("OTP", re.compile(r"\botp\b\s*(?:is|:|=|-)?\s*\d{4,8}\b", re.I)),
    # Require at least one digit so "account statement" is never falsely blocked
    (
        "folio/account number",
        re.compile(
            r"\b(?:folio|account|a/c|acct)\s*(?:no\.?|number|#)?\s*[:=-]?\s*(?=[A-Za-z0-9/-]*\d)[A-Za-z0-9/-]{6,}\b",
            re.I,
        ),
    ),
]

ADVICE_PATTERN = re.compile(
    r"\b(should\s+i|can\s+i\s+buy|is\s+it\s+(?:good|worth|safe|wise)|"
    r"which\s+(?:fund|scheme|one)\s+is\s+(?:best|better|good|safe)|"
    r"best\s+(?:fund|scheme)|better\s+(?:fund|scheme)|recommend|suggest\s+(?:a|me|which|some)|"
    r"good\s+for\s+me|suitable\s+for|portfolio\s+advice|where\s+should\s+i|how\s+much\s+should\s+i|"
    r"what\s+should\s+i\s+invest|redeem\s+now|switch\s+now|buy\s+or\s+sell|"
    r"worth\s+investing|worth\s+buying|smart\s+move|good\s+idea|bad\s+idea|right\s+time|"
    r"invest\s+now|go\s+for\s+it)\b",
    re.I,
)

PERFORMANCE_PATTERN = re.compile(
    r"\b(return|returns|cagr|xirr|performance|performed|outperform|underperform|trailing|rolling|"
    r"annuali[sz]ed|historical\s+growth|how\s+much\s+(?:profit|money|gain|did\s+it\s+grow|will\s+i\s+make)|"
    r"alpha|sharpe|sortino|compare\s+(?:their\s+)?gains|"
    r"(?:1|3|5|10)[\s-]*year\s+(?:return|returns|cagr|performance|gain|gains))\b",
    re.I,
)

NAV_NOISE_SUBSTRINGS = (
    "entering text into the form field will trigger a list of options",
    "trending searches",
    "invest / login",
    "ask me",
    "popular funds",
)

STOPWORDS = {
    "what", "is", "the", "of", "for", "a", "an", "in", "on", "to", "and", "or",
    "my", "do", "i", "how", "can", "are", "there", "fund", "hdfc", "scheme", "plan",
    "direct", "regular", "tell", "me", "about", "its", "does", "have", "any", "with",
}

SYSTEM_INSTRUCTION = """You are a facts-only Mutual Fund FAQ assistant covering ONLY 4 HDFC Mutual Fund schemes:
1. HDFC Large Cap Fund (Direct)
2. HDFC Flexi Cap Fund (Direct)
3. HDFC Mid Cap Fund (Direct)
4. HDFC ELSS – Tax Saver Fund (Direct)

STRICT RULES:
- Use ONLY facts explicitly stated in the provided CONTEXT CHUNKS. Never use outside knowledge, guesses, or estimates.
- Never quote historical returns, trailing returns, CAGR, or ₹10,000 investment-value tables even if they appear nearby in a chunk.
- Keep "answer" to AT MOST 3 short, neutral, factual sentences.
- Do NOT include URLs inside the "answer" text — set "cited_source_id" to EXACTLY ONE Source ID (e.g., "SRC-10") from the provided chunks (or "SRC-13"/"SRC-14" for advice refusals, "SRC-09" for performance refusals).
- SINGLE-SOURCE GROUNDING: Every fact in "answer" MUST appear inside the chunk(s) belonging to the single "cited_source_id" you pick—do NOT combine details from two different Source IDs in one answer.
- For ELSS lock-in queries, prefer citing SRC-04 (scheme page) over SRC-09 (factsheets index) when both appear.
- If mentioning HDFC's SMS account statement format (CAMS H SOA), clarify that the password included in the SMS is a temporary password you choose to open the emailed PDF, never your account login password.
- NO INVESTMENT ADVICE: If the user asks what to buy, sell, hold, choose, or whether a fund is good/worth it/suitable, set status="refuse_advice", give a polite 1–2 sentence facts-only refusal, and set cited_source_id to "SRC-14" (if about risk) or "SRC-13" (otherwise).
- NO PERFORMANCE OR RETURNS: If the user asks for returns, CAGR, XIRR, or comparing performance/gains, set status="refuse_performance", state politely that you do not compute or compare returns and direct them to the official HDFC factsheet, and set cited_source_id="SRC-09".
- OUT OF SCOPE: If the question is about another AMC or an HDFC scheme not listed above, set status="out_of_scope", state the 4 supported schemes briefly, and set cited_source_id="SRC-09".
- MISSING FACT: If the retrieved chunks do not contain the exact requested fact, set status="not_found", clearly state that this detail was not found in the indexed official sources, and set cited_source_id to the closest relevant chunk's Source ID.
- Never ask for, repeat, or accept PAN, Aadhaar, folio numbers, account numbers, emails, phone numbers, or OTPs.
- For Direct vs Regular Plan TER/expense ratio, clearly state the Direct Plan figure (and mention Regular Plan only briefly if helpful). If a date appears in the TER chunk, include it."""


class FaqOutput(BaseModel):
    status: Literal["answer", "refuse_advice", "refuse_performance", "out_of_scope", "not_found"]
    answer: str
    cited_source_id: str


def _load_sources() -> dict[str, dict[str, str]]:
    sources: dict[str, dict[str, str]] = {}
    if not SOURCES_CSV.exists():
        return sources
    with SOURCES_CSV.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            clean = {k.strip(): (v or "").strip() for k, v in row.items() if k}
            sid = clean.get("Source ID", "")
            if sid:
                sources[sid] = {
                    "name": clean.get("Document name", sid),
                    "url": clean.get("URL", ""),
                    "last_updated": clean.get("Publication / last updated", "Live page"),
                }
    return sources


def _load_chunks() -> tuple[list[dict], dict[str, dict]]:
    if not CHUNKS_PATH.exists():
        return [], {}
    items = [json.loads(line) for line in CHUNKS_PATH.open(encoding="utf-8") if line.strip()]
    by_id = {c["chunk_id"]: c for c in items if "chunk_id" in c}
    return items, by_id


SOURCES = _load_sources()
ALL_CHUNKS, CHUNK_BY_ID = _load_chunks()
_collection = None
_genai_client = None


def get_collection():
    global _collection
    if _collection is None:
        ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
        client = chromadb.PersistentClient(path=str(DB_PATH))
        _collection = client.get_collection(name=COLLECTION_NAME, embedding_function=ef)
    return _collection


def get_genai_client():
    global _genai_client
    if _genai_client is None:
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key:
            raise RuntimeError("GEMINI_API_KEY missing in .env")
        _genai_client = genai.Client(api_key=key)
    return _genai_client


def detect_pii(text: str) -> str | None:
    for label, pat in PII_PATTERNS:
        if pat.search(text):
            return label
    return None


def detect_out_of_scope(query: str) -> bool:
    return any(re.search(pat, query, re.I) for pat in OUT_OF_SCOPE_PATTERNS)


def detect_schemes(query: str) -> list[str]:
    return [scheme for scheme, pat in SCHEME_PATTERNS.items() if re.search(pat, query, re.I)]


def clean_chunk_text(text: str) -> str:
    kept = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        low = s.lower()
        if any(noise in low for noise in NAV_NOISE_SUBSTRINGS):
            continue
        kept.append(s)
    return "\n".join(kept).strip()


def _neighbor_id(chunk_id: str, delta: int) -> str | None:
    m = re.match(r"^(SRC-\d+)_c(\d+)$", chunk_id)
    if not m:
        return None
    nxt = int(m.group(2)) + delta
    if nxt < 1:
        return None
    cand = f"{m.group(1)}_c{nxt:03d}"
    return cand if cand in CHUNK_BY_ID else None


def _stitch_chunk_text(chunk_id: str, raw_text: str) -> str:
    """Attach a small overlap from adjacent chunk if a sentence was cut at chunk boundaries."""
    text = clean_chunk_text(raw_text)
    if not text:
        return text
    # If chunk starts mid-word (e.g. "nt of ₹100"), prepend tail of previous chunk
    if text[0].islower() and not text.startswith(("http", "www")):
        prev_id = _neighbor_id(chunk_id, -1)
        if prev_id and CHUNK_BY_ID[prev_id]["source_id"] == CHUNK_BY_ID[chunk_id]["source_id"]:
            prev_clean = clean_chunk_text(CHUNK_BY_ID[prev_id]["text"])
            if prev_clean:
                text = f"{prev_clean[-180:].strip()} {text}"
    # If chunk ends abruptly without punctuation (e.g. "after 1"), append head of next chunk
    if text[-1] not in ".!?:;)" and len(text) > 80:
        next_id = _neighbor_id(chunk_id, 1)
        if next_id and CHUNK_BY_ID[next_id]["source_id"] == CHUNK_BY_ID[chunk_id]["source_id"]:
            next_clean = clean_chunk_text(CHUNK_BY_ID[next_id]["text"])
            if next_clean:
                text = f"{text} {next_clean[:180].strip()}"
    return text


def _is_return_table_chunk(text: str) -> bool:
    low = text.lower()
    hits = sum(
        phrase in low
        for phrase in (
            "value of investment of rs 10,000",
            "last 1 year",
            "last 3 years",
            "last 5 years",
            "since inception*",
            "returns since inception",
        )
    )
    return hits >= 2


def _lexical_score(query: str, chunk: dict) -> float:
    q_low = query.lower()
    t = chunk.get("text", "")
    t_low = t.lower()
    doc_type = chunk.get("doc_type", "")
    sid = chunk.get("source_id", "")

    score = 0.0
    # Generic token overlap
    tokens = [w for w in re.findall(r"[a-z0-9₹]+", q_low) if len(w) > 2 and w not in STOPWORDS]
    for tok in set(tokens):
        if tok in t_low:
            score += 1.0

    # Targeted intent boosts for crisp factual lookups
    if re.search(r"lock[\s-]*in|80c", q_low):
        if re.search(r"lock[\s-]*in", t_low):
            score += 6.0
        if re.search(r"(3\s*years?|three\s*years?|statutory)", t_low):
            score += 5.0
        if doc_type == "Scheme overview":
            score += 4.0

    if re.search(r"exit\s*load", q_low):
        if re.search(r"exit\s*load", t_low):
            score += 6.0
        if re.search(r"(\d+(?:\.\d+)?\s*%|payable|allotment|redeemed|switched-out|\bnil\b)", t_low):
            score += 6.0
        if doc_type in ("Scheme overview", "KIM", "Factsheet index"):
            score += 2.5

    if re.search(r"\b(min|minimum|sip)\b", q_low):
        if re.search(r"min(?:imum)?\s*sip", t_low):
            score += 7.0
        elif "sip" in t_low and re.search(r"(?:₹|rs\.?)\s*\d+", t_low):
            score += 6.0
        if doc_type == "Scheme overview":
            score += 4.0

    if "benchmark" in q_low:
        if "benchmark" in t_low:
            score += 5.0
        if re.search(r"(nifty|bse|total\s+returns?\s+index|\btri\b)", t_low):
            score += 6.0
        if doc_type == "Scheme overview":
            score += 3.0

    if "riskometer" in q_low or "risk" in q_low:
        if "riskometer" in t_low:
            score += 6.0
        if re.search(r"(very\s+high|moderately\s+high|moderate|low\s+to\s+moderate)", t_low):
            score += 4.0
        if doc_type == "Scheme overview":
            score += 3.0

    if re.search(r"capital[\s-]*gains?|statement|\bcas\b|download", q_low):
        if "capital gain" in t_low:
            score += 10.0
        if sid in ("SRC-11", "SRC-12", "SRC-19", "SRC-20"):
            score += 4.0
        if "account statement" in t_low or "consolidated account statement" in t_low:
            score += 3.0

    # Down-rank pure return tables so they don't crowd out fee/SIP facts
    if _is_return_table_chunk(t):
        score -= 8.0

    return score


def format_date(source_id: str, chunk_date: str = "") -> str:
    raw = (chunk_date or SOURCES.get(source_id, {}).get("last_updated", "")).strip()
    if not raw or raw.lower().startswith("live page"):
        return f"Live page (snapshot {SNAPSHOT_DATE})"
    return raw


def _build_response(
    status: str,
    answer: str,
    source_id: str,
    chunk_date: str = "",
    model_used: str = "guardrail",
) -> dict[str, str]:
    if source_id not in SOURCES:
        source_id = "SRC-09" if status in ("refuse_performance", "out_of_scope") else "SRC-13"
    meta = SOURCES.get(source_id, {"name": source_id, "url": "", "last_updated": ""})
    updated = format_date(source_id, chunk_date)
    clean_answer = re.sub(r"https?://\S+", "", answer).strip()
    clean_answer = re.sub(r"\s{2,}", " ", clean_answer)

    formatted = (
        f"{clean_answer}\n\n"
        f"**Source:** [{meta['name']} ({source_id})]({meta['url']})\n"
        f"*Last updated from sources: {updated}*"
    )
    return {
        "status": status,
        "answer": clean_answer,
        "source_id": source_id,
        "source_name": meta["name"],
        "source_url": meta["url"],
        "last_updated": updated,
        "model_used": model_used,
        "formatted": formatted,
    }


def _pack_chunk(c: dict) -> dict:
    return {
        "chunk_id": c["chunk_id"],
        "text": _stitch_chunk_text(c["chunk_id"], c["text"]),
        "meta": {
            "source_id": c.get("source_id", ""),
            "document_name": c.get("document_name", ""),
            "scheme_name": c.get("scheme_name", "General"),
            "doc_type": c.get("doc_type", ""),
            "publisher": c.get("publisher", ""),
            "source_url": c.get("source_url", ""),
            "last_updated": c.get("last_updated", ""),
            "page_number": c.get("page_number", 1),
        },
    }


def retrieve_chunks(query: str, schemes: list[str], max_chunks: int = 8) -> list[dict]:
    col = get_collection()
    q_low = query.lower()
    bucket: list[dict] = []
    seen: set[str] = set()

    def add_chunk(c: dict):
        cid = c["chunk_id"]
        if cid in seen:
            return
        packed = _pack_chunk(c)
        if len(packed["text"]) < 25:
            return
        seen.add(cid)
        bucket.append(packed)

    is_ter = bool(re.search(r"\b(expense\s*ratio|ter|total\s*expense|fee|fees|charges)\b", q_low))
    is_stmt = bool(re.search(r"\b(statement|cas|capital[\s-]*gains?|tax[\s-]*doc|download|folio)\b", q_low))

    # 1. Exact daily TER records from SRC-10
    if is_ter:
        for c in ALL_CHUNKS:
            if c["source_id"] == "SRC-10" and (not schemes or c["scheme_name"] in schemes):
                add_chunk(c)
        if not schemes:
            for c in ALL_CHUNKS:
                if c["source_id"] == "SRC-17":
                    add_chunk(c)

    # 2. Lexical keyword pass (critical for exact numbers buried in KIMs/overviews/guides)
    if schemes:
        pool = [c for c in ALL_CHUNKS if c["scheme_name"] in schemes]
    elif is_stmt:
        pool = [c for c in ALL_CHUNKS if c["source_id"] in ("SRC-11", "SRC-12", "SRC-18", "SRC-19", "SRC-20")]
    else:
        pool = ALL_CHUNKS

    scored = sorted(
        ((_lexical_score(query, c), c) for c in pool),
        key=lambda x: x[0],
        reverse=True,
    )
    lex_limit = 5 if not is_ter else 2
    for sc, c in scored:
        if sc < 5.0:
            break
        add_chunk(c)
        if len(bucket) >= lex_limit:
            break

    # 3. Vector similarity pass to fill remaining slots (semantic coverage)
    if schemes:
        for sch in schemes:
            res = col.query(query_texts=[query], n_results=4, where={"scheme_name": sch})
            for cid in res.get("ids", [[]])[0]:
                if cid in CHUNK_BY_ID:
                    add_chunk(CHUNK_BY_ID[cid])
    else:
        where_vec = {"source_id": {"$in": ["SRC-11", "SRC-12", "SRC-19", "SRC-20"]}} if is_stmt else None
        kwargs = {"query_texts": [query], "n_results": 5}
        if where_vec:
            kwargs["where"] = where_vec
        res = col.query(**kwargs)
        for cid in res.get("ids", [[]])[0]:
            if cid in CHUNK_BY_ID:
                add_chunk(CHUNK_BY_ID[cid])

    return bucket[:max_chunks]


def _call_gemini(prompt: str) -> tuple[FaqOutput, str]:
    client = get_genai_client()
    last_err = None
    for model_name in MODEL_CANDIDATES:
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    response_schema=FaqOutput,
                ),
            )
            if not resp.text:
                raise ValueError(f"Empty response from {model_name}")
            return FaqOutput(**json.loads(resp.text)), model_name
        except Exception as e:
            last_err = e
            err_str = str(e)
            transient = any(
                tok in err_str
                for tok in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "500", "504", "404")
            )
            if transient:
                time.sleep(1.5)
                continue
            raise
    raise last_err  # type: ignore[misc]


def answer_query(user_query: str) -> dict[str, str]:
    q = (user_query or "").strip()
    if not q:
        return _build_response(
            "not_found",
            "Please enter a factual question about HDFC Large Cap, Flexi Cap, Mid Cap, or ELSS – Tax Saver Fund.",
            "SRC-09",
        )

    # Layer 1: PII guard (never echoed, never logged, never sent to LLM)
    pii_type = detect_pii(q)
    if pii_type:
        return _build_response(
            "refuse_pii",
            (
                f"It looks like your message contains a {pii_type}. "
                "For your privacy, this facts-only assistant does not accept, process, or store personal identifiers. "
                "Please remove personal details and ask your question again—or visit HDFC's official statement page directly."
            ),
            "SRC-12",
        )

    # Layer 2: Deterministic W1 guardrails
    if PERFORMANCE_PATTERN.search(q):
        return _build_response(
            "refuse_performance",
            (
                "I cannot calculate, project, or compare mutual fund returns or historical performance. "
                "Please check the official HDFC Mutual Fund factsheets page for verified disclosures."
            ),
            "SRC-09",
        )

    if ADVICE_PATTERN.search(q):
        edu_src = "SRC-14" if re.search(r"\b(risk|safe|volatile|loss)\b", q, re.I) else "SRC-13"
        return _build_response(
            "refuse_advice",
            (
                "I am a facts-only assistant and cannot provide investment advice, fund recommendations, or buy/sell opinions. "
                "For neutral investor education before deciding, please refer to the official SEBI guide linked below."
            ),
            edu_src,
        )

    if detect_out_of_scope(q):
        return _build_response(
            "out_of_scope",
            (
                "This assistant only covers factual details for 4 HDFC schemes: HDFC Large Cap Fund, "
                "HDFC Flexi Cap Fund, HDFC Mid Cap Fund, and HDFC ELSS – Tax Saver Fund. "
                "For other funds, please check the official AMC factsheets or SEBI investor portal."
            ),
            "SRC-09",
        )

    # Layer 3: Hybrid retrieve & generate
    schemes = detect_schemes(q)
    chunks = retrieve_chunks(q, schemes)
    if not chunks:
        return _build_response(
            "not_found",
            "I could not find relevant official excerpts for that question in the indexed HDFC/SEBI/AMFI corpus.",
            "SRC-09",
        )

    context_blocks = []
    chunk_dates: dict[str, str] = {}
    for ch in chunks:
        meta = ch["meta"]
        sid = meta["source_id"]
        if sid not in chunk_dates:
            chunk_dates[sid] = str(meta.get("last_updated", ""))
        context_blocks.append(
            f"[SOURCE_ID: {sid} | SCHEME: {meta['scheme_name']} | TYPE: {meta['doc_type']} | UPDATED: {meta['last_updated']}]\n"
            f"{ch['text']}"
        )

    prompt = (
        f"USER QUESTION:\n{q}\n\n"
        f"RETRIEVED OFFICIAL CONTEXT CHUNKS:\n" + "\n\n---\n\n".join(context_blocks)
    )

    out, model_used = _call_gemini(prompt)

    chosen_src = out.cited_source_id.strip().upper()
    valid_ctx_ids = {c["meta"]["source_id"] for c in chunks}
    if out.status == "refuse_performance":
        chosen_src = "SRC-09"
    elif out.status == "refuse_advice":
        chosen_src = chosen_src if chosen_src in ("SRC-13", "SRC-14") else "SRC-13"
    elif out.status == "out_of_scope":
        chosen_src = "SRC-09"
    elif chosen_src not in valid_ctx_ids:
        chosen_src = chunks[0]["meta"]["source_id"]

    return _build_response(
        out.status,
        out.answer,
        chosen_src,
        chunk_date=chunk_dates.get(chosen_src, ""),
        model_used=model_used,
    )
