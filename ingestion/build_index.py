import json
from pathlib import Path
import chromadb
from chromadb.utils import embedding_functions

CHUNKS_PATH = Path("data/processed/chunks.jsonl")
DB_PATH = Path("vector_store")
COLLECTION_NAME = "mf_faq_corpus"
EMBED_MODEL = "all-MiniLM-L6-v2"
BATCH_SIZE = 64

chunks = [json.loads(line) for line in CHUNKS_PATH.open(encoding="utf-8") if line.strip()]
print(f"Loaded {len(chunks)} chunks from {CHUNKS_PATH}")

DB_PATH.mkdir(parents=True, exist_ok=True)
ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
client = chromadb.PersistentClient(path=str(DB_PATH))

# Clean rebuild so re-running never creates duplicate IDs
try:
    client.delete_collection(COLLECTION_NAME)
except Exception:
    pass

collection = client.create_collection(
    name=COLLECTION_NAME,
    embedding_function=ef,
    metadata={"hnsw:space": "cosine"},
)

for start in range(0, len(chunks), BATCH_SIZE):
    batch = chunks[start : start + BATCH_SIZE]
    ids = [str(c["chunk_id"]) for c in batch]
    docs = [str(c["text"]) for c in batch]
    metas = [
        {
            "chunk_id": str(c.get("chunk_id") or ""),
            "source_id": str(c.get("source_id") or ""),
            "document_name": str(c.get("document_name") or ""),
            "scheme_name": str(c.get("scheme_name") or "General"),
            "doc_type": str(c.get("doc_type") or ""),
            "publisher": str(c.get("publisher") or ""),
            "source_url": str(c.get("source_url") or ""),
            "last_updated": str(c.get("last_updated") or ""),
            "page_number": int(c.get("page_number") or 1),
        }
        for c in batch
    ]
    collection.add(ids=ids, documents=docs, metadatas=metas)
    print(f"Indexed {min(start + BATCH_SIZE, len(chunks))}/{len(chunks)} chunks")

print(f"\nVector store ready at '{DB_PATH}/' ({collection.count()} vectors in '{COLLECTION_NAME}')")

# Smoke-test retrieval accuracy across schemes and general FAQs
tests = [
    ("What is the expense ratio (TER) of HDFC Large Cap Fund Direct Plan?", "HDFC Large Cap Fund"),
    ("What is the lock-in period for HDFC ELSS Tax Saver Fund?", "HDFC ELSS – Tax Saver Fund"),
    ("What is the exit load of HDFC Mid Cap Fund?", "HDFC Mid Cap Fund"),
    ("What is the benchmark and riskometer of HDFC Flexi Cap Fund?", "HDFC Flexi Cap Fund"),
    ("How do I download my capital gains statement?", None),
]

print("\n=== Retrieval Smoke Tests (Top 3 per query) ===")
for query, scheme_filter in tests:
    print(f"\nQ: {query}  [filter={scheme_filter}]")
    kwargs = {"query_texts": [query], "n_results": 3}
    if scheme_filter:
        kwargs["where"] = {"scheme_name": scheme_filter}
    res = collection.query(**kwargs)
    for idx in range(len(res["ids"][0])):
        meta = res["metadatas"][0][idx]
        dist = res["distances"][0][idx]
        snippet = res["documents"][0][idx].replace("\n", " ")[:130]
        print(f"  {idx+1}. {meta['source_id']} | {meta['doc_type']} | dist={dist:.3f} | {snippet}...")
