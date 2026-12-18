import os
from pathlib import Path
from dotenv import load_dotenv

here = Path(__file__).parent
env_path = here / ".env"

print("Folder:", here)
print(".env exists:", env_path.exists())

load_dotenv(env_path)
key = os.getenv("GEMINI_API_KEY")
print("API key found:", bool(key))
if key:
    print("Key length:", len(key), "(Gemini keys are usually about 39)")
else:
    first_line = env_path.read_text().splitlines()[0] if env_path.exists() and env_path.read_text().strip() else "(file is empty)"
    print("First part of .env line:", first_line.split("=")[0] + "=...")
