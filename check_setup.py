"""
check_setup.py - Verify the environment and the Gemini API key.

Run:  python check_setup.py

It checks the libraries, checks that an API key is configured, lists the
Gemini Flash models your key can use, and makes one tiny test call.
The API key itself is never printed.
"""

import sys

import config

print(f"{config.APP_NAME} - setup check\n")

missing = []
for module in ("streamlit", "google.genai", "pymupdf", "dotenv", "reportlab", "pandas"):
    try:
        __import__(module)
        print(f"  OK   {module}")
    except ImportError:
        print(f"  MISSING {module}")
        missing.append(module)
if missing:
    sys.exit("\nInstall missing libraries with:  pip install -r requirements.txt")

api_key = config.get_api_key()
if not api_key:
    sys.exit("\nGEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
print("\n  OK   GEMINI_API_KEY found (hidden)")
if api_key.startswith("sk-"):
    sys.exit("\nThis key starts with 'sk-', which is an OpenAI/OpenRouter key, not a Gemini "
             "key.\nGemini keys start with 'AIza'. Create one free at "
             "https://aistudio.google.com/apikey")

from google import genai  # noqa: E402

from agent.research_agent import friendly_api_error  # noqa: E402

client = genai.Client(api_key=api_key)
try:
    flash_models = sorted(
        m.name.replace("models/", "")
        for m in client.models.list()
        if "flash" in m.name and "generateContent" in (m.supported_actions or [])
    )
except Exception as error:
    sys.exit(f"\nCould not list models: {friendly_api_error(error)}")

print("\nGemini Flash models available to your key:")
for name in flash_models:
    print("   -", name)

model = config.get_model_name()
print(f"\nConfigured model: {model}"
      + ("" if model in flash_models else "  (WARNING: not in the list above!)"))
working = None
for candidate in [model] + [m for m in config.FALLBACK_GEMINI_MODELS if m != model]:
    try:
        reply = client.models.generate_content(
            model=candidate, contents="Reply with the single word: ready")
        print(f"Test call with {candidate}: {(reply.text or '').strip()}")
        working = candidate
        break
    except Exception as error:
        print(f"Test call with {candidate} failed: {friendly_api_error(error)}")
if not working:
    sys.exit("\nNo model answered. Wait a minute and run this check again.")
if working != model:
    print(f"\nNote: {model} is busy right now; the app will automatically use {working}.")
print("\nAll good - run:  streamlit run app.py")
