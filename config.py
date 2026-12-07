"""
config.py - All application settings live here, in one place.

Change the model name or limits here instead of editing code elsewhere.
"""

import os

from dotenv import load_dotenv

# Load variables from a local ".env" file (if it exists) into os.environ.
# On Streamlit Cloud there is no .env file; we use st.secrets instead.
load_dotenv()

# ---------------- App information ----------------
APP_NAME = "ResearchMate AI"
APP_TAGLINE = "AI-Powered Research Paper Analysis and Question Answering Assistant"
APP_VERSION = "1.0.0"

# ---------------- Gemini model ----------------
# A fast, free-tier-friendly Gemini Flash model (stable as of Dec 2026).
# It can be overridden with the GEMINI_MODEL environment variable / secret
# without touching the code. Run "python check_setup.py" to list the models
# your API key can use.
# Flash-Lite is the default because its FREE tier allows 500 requests per day
# (15 per minute), versus only 20 per day (5 per minute) for the Flash models.
# One analysis = 1 request, one chat question = 1 request.
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

# If the main model is unavailable (not offered to your key, free-tier quota
# used up, or overloaded), the agent automatically tries these, in order.
FALLBACK_GEMINI_MODELS = [
    "gemini-3.1-flash-lite",  # also 500 requests/day on the free tier
    "gemini-3.6-flash",       # stronger, but only 20 requests/day free
    "gemini-3.8-flash",       # stronger, but only 20 requests/day free
]

# If every model is busy, wait this many seconds and try the whole list once more.
BUSY_RETRY_WAIT_SECONDS = 5

# Sampling temperature. None = use the model's default. Google recommends the
# default for Gemini 3 models; grounding is enforced through the prompts instead.
GEMINI_TEMPERATURE = None

# How much the model "thinks" before answering (Gemini 3 models only).
# "low" was ~40% faster than the default in our tests with the same extraction
# quality. Set to None to use the model's default.
GEMINI_THINKING_LEVEL = "low"

# Maximum seconds to wait for one Gemini response before giving up.
GEMINI_TIMEOUT_SECONDS = 120

# How many earlier chat turns are sent with a new question (for follow-ups).
CHAT_HISTORY_TURNS = 3

# ---------------- Upload limits ----------------
MAX_FILE_SIZE_MB = 15
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
MAX_PAGES = 150  # very long documents are rejected to protect API quota

# ---------------- Text processing ----------------
CHUNK_SIZE_CHARS = 1500      # size of each text chunk used for retrieval
CHUNK_OVERLAP_CHARS = 200    # overlap so sentences are not cut in half
TOP_K_CHUNKS = 6             # how many chunks to send to Gemini per question
MAX_ANALYSIS_CHARS = 120_000  # cap on paper text sent for the full summary


def _read_streamlit_secret(name: str):
    """Return a value from Streamlit secrets, or None if unavailable.

    st.secrets raises an error when no secrets.toml exists, so we guard it.
    """
    try:
        import streamlit as st

        if name in st.secrets:
            return str(st.secrets[name]).strip()
    except Exception:
        pass
    return None


def get_setting(name: str, default=None):
    """Look up a setting: Streamlit secrets first, then environment variables."""
    value = _read_streamlit_secret(name)
    if value:
        return value
    value = os.getenv(name, "").strip()
    return value or default


def get_api_key():
    """Return the Gemini API key, or None if it has not been configured."""
    key = get_setting("GEMINI_API_KEY")
    # Ignore the placeholder text from the example files.
    if not key or key == "paste-your-key-here":
        return None
    return key


def get_model_name() -> str:
    """Return the Gemini model name to use."""
    return get_setting("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
