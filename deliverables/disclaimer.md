# Disclaimer & Privacy Notice — HDFC MF Facts-Only FAQ Assistant

## 1. Exact In-App UI Copy (`app/ui.py`)

**Welcome line:**
> Welcome! Ask factual questions about **HDFC Large Cap**, **HDFC Flexi Cap**, **HDFC Mid Cap**, and **HDFC ELSS – Tax Saver** (Direct Plan), grounded strictly in official HDFC AMC, SEBI, and AMFI public pages.

**Visible disclaimer & privacy banner:**
> **Facts-only. No investment advice.** Do not share PAN, Aadhaar, folio/account numbers, emails, phone numbers, or OTPs.

**Redaction placeholder used in session state when PII is detected:**
> `[Message redacted — personal identifier detected]`

---

## 2. Extended Notice (For Submission & Documentation)

### Facts-Only Information — Not Investment Advice
This assistant is an educational RAG prototype covering factual, publicly disclosed information for four HDFC Mutual Fund schemes (Direct Plan focus): **HDFC Large Cap Fund**, **HDFC Flexi Cap Fund**, **HDFC Mid Cap Fund**, and **HDFC ELSS – Tax Saver Fund**. It is not a SEBI-registered Investment Adviser, distributor, or portfolio manager, and it does not recommend buying, selling, holding, switching, or selecting any mutual fund scheme.

### No Return Calculations or Performance Comparisons
This assistant does not compute, project, rank, or compare mutual fund returns, CAGR, XIRR, or historical performance. For official performance disclosures, please consult HDFC Mutual Fund's official factsheets page (`https://www.hdfcfund.com/mutual-funds/factsheets`).

### Source Grounding & Data Freshness
Every factual response is grounded in the curated public sources listed in `sources.csv` (`SRC-01` through `SRC-21`), drawn from official HDFC AMC, SEBI, and AMFI web pages and documents:
- **Live web page snapshots:** `18 Dec 2026`
- **Total Expense Ratio (TER) statutory disclosure:** `16-Dec-2026` (expense ratios can change daily)
- **KIM / SID documents:** dated `25 Nov 2026`
- **Factsheet index:** latest listed `Nov 2026`

Official disclosures, fees, exit loads, and regulatory rules may change after these snapshot dates. Always verify current terms directly on the linked official source or Scheme Information Document (SID) before acting.

### Privacy & Personal Identifiers (PII)
Do not enter personal or financial identifiers—including PAN, Aadhaar, folio or bank account numbers, email addresses, phone numbers, passwords, or OTPs—into this chat. Deterministic pattern checks intercept common identifier formats before any request reaches the language model, avoid echoing the identifier in the reply, and redact flagged messages from Streamlit's in-memory session state. This application does not connect to investor accounts, execute transactions, or maintain persistent chat logs.

### Standard Mutual Fund Notice
Mutual fund investments are subject to market risks. Please read all scheme-related documents (SID, KIM, and SAI) carefully before making any investment decision.
