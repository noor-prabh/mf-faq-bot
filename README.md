# HDFC Mutual Fund — Facts-Only FAQ Assistant

A Retrieval-Augmented Generation (RAG) prototype built for the INDMoney milestone assignment. It answers factual questions about four HDFC Mutual Fund equity schemes using only official HDFC AMC, SEBI, and AMFI public pages, with strict guardrails against investment advice, return calculations, out-of-scope funds, and personal identifiers (PII).

- **Live App:** https://mutual-fund-faqs.streamlit.app
- **Repository:** https://github.com/noor-prabh/mf-faq-bot
- **Deployment:** Streamlit Community Cloud (`main` branch, entrypoint `app/ui.py`, Python 3.12 runtime)
- **Snapshot Date:** `18 Dec 2026` (TER disclosure as of `16-Dec-2026`; KIM/SID PDFs dated `25 Nov 2026`; latest factsheet listed: `Nov 2026`)

## Scope — 4 Supported Schemes (Direct Plan Focus)

1. HDFC Large Cap Fund (Direct)
2. HDFC Flexi Cap Fund (Direct)
3. HDFC Mid Cap Fund (Direct)
4. HDFC ELSS – Tax Saver Fund (Direct)

## What It Does vs. What It Refuses

| Category | Behavior | Cited Source |
| --- | --- | --- |
| **Factual scheme & service FAQs** | TER/expense ratios, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, and statement/CAS download steps in at most 3 neutral sentences with **one** verified URL and a `Last updated from sources` footer. | Mapped from `sources.csv` (`SRC-01`–`SRC-21`) |
| **Investment advice / suitability** | Refuses buy/sell/hold opinions and recommendation prompts (including colloquial phrases such as "smart move"). | `SRC-13` (or `SRC-14` for risk-related prompts) |
| **Performance / returns** | Declines return calculations, CAGR/XIRR, or multi-year comparisons. | `SRC-09` (HDFC factsheets page) |
| **Out-of-scope AMCs / schemes** | States the 4 supported HDFC schemes briefly and points to official AMC/SEBI disclosures. | `SRC-09` |
| **Personal identifiers (PII)** | Detects PAN, Aadhaar, phone numbers, email addresses, OTPs, and folio/account numbers **before** calling the LLM, refuses without echoing the value, and redacts the user bubble in Streamlit session state. | `SRC-12` |

## Architecture & Tech Stack

- **Corpus (`sources.csv` → `data/processed/chunks.jsonl`):** 21 curated official HDFC AMC, SEBI, and AMFI URLs cleaned and chunked into **591 chunks** (`1000` chars max, `150` char overlap). The 137-page monthly factsheet (`SRC-09`) was filtered down to the **8 pages** covering the 4 target schemes (pages `7–8`, `11–12`, `13–14`, `69–70`), dropping table-of-contents pages, unrelated Fund-of-Funds pages, and fund manager performance tables (`116–117`).
- **Vector Store (`vector_store/`):** Local ChromaDB (`mf_faq_corpus`, cosine similarity) embedded with `sentence-transformers` (`all-MiniLM-L6-v2`).
- **RAG Engine (`app/rag.py`):**
  - Layer 1: Deterministic PII blocker (runs before retrieval, logging, or LLM calls).
  - Layer 2: Deterministic intent guardrails for performance comparisons, investment advice, and out-of-scope schemes/AMCs.
  - Layer 3: Hybrid retrieval combining `SRC-10` direct TER lookup, lexical keyword scoring (with neighbor-chunk stitching and down-ranking of return tables), and ChromaDB vector search.
  - Generation: Structured JSON output via `google-genai` using `gemini-3.5-flash-lite`, with automatic fallback rotation across `gemini-3.1-flash-lite`, `gemini-3.6-flash`, and `gemini-2.5-flash-lite` on transient errors (`429`/`500`/`503`/`504`). URLs are mapped exclusively in Python from `sources.csv` so links cannot be fabricated.
- **UI (`app/ui.py`):** Lightweight Streamlit chat interface with welcome scope note, 3 clickable example questions, visible disclaimer and privacy notice, in-memory session chat only, `st.secrets` support, and a `pysqlite3-binary` SQLite shim for Linux hosting.

### Corpus Distribution (591 Chunks)

| Scheme / Group | Chunks |
| --- | ---: |
| HDFC Mid Cap Fund | 320 |
| HDFC Flexi Cap Fund | 92 |
| HDFC ELSS – Tax Saver Fund | 88 |
| General (SEBI / AMFI / investor guides) | 66 |
| HDFC Large Cap Fund | 19 |
| All schemes (common service guides) | 6 |

## Run Locally

```bash
git clone [https://github.com/noor-prabh/mf-faq-bot.git](https://github.com/noor-prabh/mf-faq-bot.git)
cd mf-faq-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r app/requirements.txt
```

Create a `.env` file in the project root (never commit it):

```env
GEMINI_API_KEY=your_gemini_api_key
```

Launch the app:

```bash
streamlit run app/ui.py
```

*(Note: The pre-built index in `vector_store/` is included in the repository. To rebuild from parsed sources locally, install the full root `requirements.txt` and run `python ingestion/build_chunks.py && python ingestion/build_index.py`. Verified locally on Python 3.14/macOS and deployed on Python 3.12/Linux via Streamlit Community Cloud.)*

## Repository Structure

```text
mf-faq-bot/
├── app/
│   ├── rag.py               # Guardrails, hybrid retrieval, Gemini call, single-source citation
│   ├── ui.py                # Streamlit UI + Linux pysqlite3 shim
│   └── requirements.txt     # Lean deployment dependencies for Streamlit Cloud
├── data/processed/
│   └── chunks.jsonl         # 591 cleaned chunks with source metadata
├── vector_store/            # Pre-built ChromaDB index (mf_faq_corpus)
├── ingestion/               # Scripts used to download, parse, chunk, index, and test
├── deliverables/
│   ├── sample_qa.md         # 10 verified Q&As with statuses, links, and dates
│   └── disclaimer.md        # UI disclaimer text and extended compliance notice
├── sources.csv              # 21 curated official HDFC AMC / SEBI / AMFI URLs
└── requirements.txt         # Full local ingestion + app dependencies
```

## Known Limitations

- **Asymmetric scheme depth:** `HDFC Large Cap Fund` has 19 chunks (`SRC-01`, `SRC-09`, `SRC-10`) because separate KIM/SID PDFs were not added for it in this snapshot, unlike the other three schemes.
- **Snapshot freshness:** Expense ratios reflect the `16-Dec-2026` statutory disclosure file; actual TERs can change daily. Live page snapshots date to `18 Dec 2026`.
- **Single-source blending quirk (mitigated):** Early tests on investor-service queries blended facts across `SRC-11`, `SRC-12`, and `SRC-20` while citing only one URL. Adding an explicit `SINGLE-SOURCE GROUNDING` prompt rule resolved the blending in re-tests, though minor source phrasing (such as `"our IVR"` echoed from HDFC's page) can still appear verbatim.
- **Abbreviated SMS wording:** HDFC's `request-statement` page specifies omitting the folio check digit in its `56767` SMS format; the bot occasionally abbreviates that to `<Folio Number>`.
- **No live NAV or portfolio calculations:** Real-time NAV lookups, personalized tax calculations, and historical return comparisons are intentionally out of scope.
- **Free-tier cold starts:** Streamlit Community Cloud free deployments sleep after extended inactivity and take a few moments to wake while loading the local embedding model.

## Submission Deliverables

- `sources.csv` — 21 official HDFC AMC, SEBI, and AMFI URLs
- `deliverables/sample_qa.md` — 10 verified Q&As from `ingestion/test_rag.py`
- `deliverables/disclaimer.md` — Exact UI disclaimer snippet and full notice
