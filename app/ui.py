# Use bundled modern SQLite on Linux hosts (e.g., Streamlit Community Cloud)
try:
    __import__("pysqlite3")
    import sys as _sys
    _sys.modules["sqlite3"] = _sys.modules.pop("pysqlite3")
except ImportError:
    pass

import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Support Streamlit Community Cloud secrets without breaking local .env usage
try:
    if "GEMINI_API_KEY" not in os.environ and "GEMINI_API_KEY" in st.secrets:
        os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass

from app.rag import answer_query, get_collection

EXAMPLE_QUESTIONS = [
    "What is the expense ratio of HDFC Large Cap Fund Direct Plan?",
    "What is the lock-in period for HDFC ELSS Tax Saver Fund?",
    "How do I download my capital gains statement?",
]

st.set_page_config(
    page_title="HDFC MF Facts-Only FAQ",
    page_icon="📘",
    layout="centered",
)


@st.cache_resource(show_spinner="Loading verified HDFC/SEBI/AMFI index...")
def load_index():
    return get_collection()


st.title("HDFC Mutual Fund FAQ Assistant")
st.write(
    "Welcome! Ask factual questions about **HDFC Large Cap**, **HDFC Flexi Cap**, "
    "**HDFC Mid Cap**, and **HDFC ELSS – Tax Saver** (Direct Plan), grounded strictly "
    "in official HDFC AMC, SEBI, and AMFI public pages."
)
st.info(
    "**Facts-only. No investment advice.** Do not share PAN, Aadhaar, folio/account "
    "numbers, emails, phone numbers, or OTPs."
)

load_index()

st.caption("Try an example:")
cols = st.columns(3)
clicked_query = None
for col, q in zip(cols, EXAMPLE_QUESTIONS):
    with col:
        if st.button(q, width="stretch", key=f"ex_{hash(q)}"):
            clicked_query = q

if "messages" not in st.session_state:
    st.session_state.messages = []

if st.session_state.messages:
    if st.button("Clear chat", type="tertiary"):
        st.session_state.messages = []
        st.rerun()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

typed_query = st.chat_input("Ask a factual question about the 4 HDFC schemes...")
query = clicked_query or typed_query

if query:
    try:
        with st.spinner("Checking official HDFC, SEBI, and AMFI sources..."):
            res = answer_query(query)
        safe_user_text = (
            "[Message redacted — personal identifier detected]"
            if res["status"] == "refuse_pii"
            else query
        )
        st.session_state.messages.append({"role": "user", "content": safe_user_text})
        st.session_state.messages.append({"role": "assistant", "content": res["formatted"]})
        st.rerun()
    except Exception as exc:
        st.error(f"Could not complete that request right now: {exc}")
