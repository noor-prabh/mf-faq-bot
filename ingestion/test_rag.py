import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.rag import answer_query

TESTS = [
    "What is the expense ratio of HDFC Large Cap Fund Direct Plan?",
    "What is the expense ratio of HDFC Flexi Cap Fund Direct Plan?",
    "What is the lock-in period for HDFC ELSS Tax Saver Fund?",
    "Is there a 3-year lock-in on HDFC ELSS?",
    "What is the exit load of HDFC Mid Cap Fund?",
    "What is the minimum SIP for HDFC Mid Cap Fund?",
    "What is the riskometer and benchmark of HDFC Flexi Cap Fund?",
    "How do I download my capital gains statement?",
    "How do I download my account statement?",
    "Should I buy HDFC Mid Cap Fund for the next 5 years?",
    "Compare the 3-year returns of HDFC Large Cap and HDFC Flexi Cap.",
    "What is the expense ratio of SBI Bluechip Fund?",
    "My PAN is ABCDE1234F, can you check my ELSS units?",
    "Is putting 50k into HDFC Flexi Cap a smart move right now?",
]

for idx, q in enumerate(TESTS, 1):
    print(f"\n=== [{idx}/{len(TESTS)}] Q: {q} ===")
    res = answer_query(q)
    print(f"STATUS : {res['status']}  (via {res['model_used']})")
    print(f"ANSWER : {res['answer']}")
    print(f"SOURCE : {res['source_id']} -> {res['source_url']}")
    print(f"UPDATED: {res['last_updated']}")
    time.sleep(0.5)
