import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).parent / ".env")
key = os.getenv("GEMINI_API_KEY", "")

print("Starts with AIza:", key.startswith("AIza"))
print("Has spaces or quotes:", any(c in key for c in " '\""))
print("Contains the word GEMINI:", "GEMINI" in key.upper())

try:
    client = genai.Client(api_key=key)
    reply = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Reply with exactly: Gemini is working."
    )
    print("Gemini says:", reply.text)
except Exception as e:
    print("ERROR:", str(e)[:300])
