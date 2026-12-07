"""
agent/research_agent.py - The ResearchMate AI agent.

The agent owns five tools and picks the right one for each operation:

  Tool                     Type                 What it does
  -----------------------  -------------------  ---------------------------------
  1. pdf_extractor         Python (no AI)       PDF -> page-wise text + metadata
  2. paper_analyzer        LLM (Gemini)         text -> structured paper summary
  3. context_retriever     Python (no AI)       question -> relevant passages
  4. research_qa           LLM (Gemini)         question + passages -> answer
  5. report_generator      Python (no AI)       analysis -> TXT / PDF report

Every step is written to self.activity_log so the UI can show the user
exactly which tool ran (useful for transparency and for the viva demo).
"""

import time

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

import config
from agent.prompts import QA_PROMPT, SYSTEM_INSTRUCTION
from tools import report_generator
from tools.paper_analyzer import PaperAnalysis, build_analysis_prompt, clean_analysis
from tools.pdf_extractor import extract_pdf
from tools.retriever import KeywordRetriever
from utils.text_processing import chunk_pages, tokenize


class AIServiceError(Exception):
    """A Gemini problem, already translated into a friendly message."""


class QAAnswer(BaseModel):
    answer: str
    found_in_paper: bool
    pages: list[int]


def friendly_api_error(error: Exception) -> str:
    """Translate an exception into a message an ordinary user understands.

    The API key is never included in these messages.
    """
    if isinstance(error, genai_errors.APIError):
        code = getattr(error, "code", None)
        text = str(getattr(error, "message", "") or "").lower()
        if code == 400 and ("api key" in text or "api_key" in text):
            return "The Gemini API key is invalid. Please check GEMINI_API_KEY."
        if code in (401, 403):
            return ("The Gemini API key is invalid or does not have permission. "
                    "Please check GEMINI_API_KEY.")
        if code == 429:
            return ("Gemini API quota or rate limit reached (free tier). Please wait "
                    "about a minute and try again.")
        if code == 404:
            return ("The configured Gemini model is not available for this API key. "
                    "Set GEMINI_MODEL to a model listed by 'python check_setup.py'.")
        if code is not None and code >= 500:
            return "The Gemini service is temporarily unavailable. Please try again shortly."
        return f"The Gemini API returned an error (code {code}). Please try again."
    name = type(error).__name__.lower()
    if "connect" in name or "timeout" in name or "network" in name:
        return "Could not connect to the Gemini API. Please check your internet connection."
    return "The AI model could not complete the request. Please try again."


class ResearchAgent:
    """A simple tool-using agent for one research paper per session."""

    def __init__(self, api_key: str | None, model_name: str | None = None):
        self.api_key = api_key
        self.model_name = model_name or config.get_model_name()
        # A timeout stops the app from waiting forever if Gemini is slow.
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=config.GEMINI_TIMEOUT_SECONDS * 1000),
        ) if api_key else None
        self.document = None      # output of Tool 1
        self.chunks = []          # text chunks for retrieval
        self.retriever = None     # Tool 3
        self.analysis = None      # output of Tool 2
        self.activity_log = []    # list of {"tool", "kind", "detail"}
        self.unavailable_models = set()  # models that returned 404 for this key

    # ------------------------------------------------------------------
    # The agent's "brain": choose a tool for the requested operation.
    # ------------------------------------------------------------------
    def run(self, operation: str, **kwargs):
        """Single entry point. operation is one of:
        'load_pdf', 'analyze', 'ask', 'report_txt', 'report_pdf'.
        """
        routes = {
            "load_pdf": self._tool_extract_pdf,
            "analyze": self._tool_analyze_paper,
            "ask": self._tool_answer_question,
            "report_txt": self._tool_report_txt,
            "report_pdf": self._tool_report_pdf,
        }
        if operation not in routes:
            raise ValueError(f"Unknown operation: {operation}")
        return routes[operation](**kwargs)

    def _log(self, tool: str, kind: str, detail: str):
        self.activity_log.append({"tool": tool, "kind": kind, "detail": detail})

    # ------------------------------------------------------------------
    # Tool 1 - PDF Extractor (Python)
    # ------------------------------------------------------------------
    def _tool_extract_pdf(self, file_name: str, file_bytes: bytes) -> dict:
        document = extract_pdf(file_name, file_bytes)
        self.document = document
        self.analysis = None
        self.chunks = chunk_pages(
            document["pages"], config.CHUNK_SIZE_CHARS, config.CHUNK_OVERLAP_CHARS
        )
        self.retriever = KeywordRetriever(self.chunks)
        self._log("PDF Extractor", "Python tool",
                  f"Extracted {document['extracted_pages']}/{document['total_pages']} pages, "
                  f"{len(self.chunks)} text chunks indexed")
        return document

    # ------------------------------------------------------------------
    # Gemini helper with model fallback and friendly errors
    # ------------------------------------------------------------------
    def _generate(self, prompt: str, schema):
        if self.client is None:
            raise AIServiceError(
                "Gemini API key is missing. Add GEMINI_API_KEY to your .env file "
                "(local) or to Streamlit Secrets (cloud), then restart the app."
            )
        # Try the current model first, then the fallbacks. Models that do not
        # exist for this key (404) are skipped for the rest of the session.
        models = [self.model_name] + [
            m for m in config.FALLBACK_GEMINI_MODELS if m != self.model_name
        ]
        error_codes = []
        for round_number in range(2):  # 2nd round only if every model was busy
            if round_number == 1:
                time.sleep(config.BUSY_RETRY_WAIT_SECONDS)
            for model in models:
                if model in self.unavailable_models:
                    continue
                try:
                    parsed = self._call_model(model, prompt, schema)
                    self.model_name = model  # remember the model that worked
                    return parsed
                except genai_errors.APIError as error:
                    code = error.code or 0
                    error_codes.append(code)
                    daily_quota_used = code == 429 and "PerDay" in str(error.details)
                    if code == 404 or daily_quota_used:
                        # Model not offered, or today's free quota is used up:
                        # do not try it again in this session.
                        self.unavailable_models.add(model)
                    elif code != 429 and code < 500:
                        # Invalid key, bad request, ... -> trying other models won't help.
                        raise AIServiceError(friendly_api_error(error)) from None
                    # 404 / 429 (quota) / 5xx (busy): try the next model.
                except AIServiceError:
                    raise
                except Exception as error:  # network problems, bad JSON, ...
                    raise AIServiceError(friendly_api_error(error)) from None
            if not any(code >= 500 for code in error_codes):
                break  # nothing was merely "busy", so waiting will not help

        quota_hit = 429 in error_codes
        busy_hit = any(code >= 500 for code in error_codes)
        if quota_hit and not busy_hit:
            raise AIServiceError(
                "The free Gemini quota for this API key is used up on all available "
                "models. Per-minute limits reset within a minute; daily limits reset "
                "at midnight Pacific Time. Please try again later."
            )
        if quota_hit and busy_hit:
            raise AIServiceError(
                "Gemini is unavailable right now: the free quota is used up on some "
                "models and the others are busy (high demand). Please wait a minute "
                "and try again."
            )
        if not error_codes:  # every model was already marked unavailable
            raise AIServiceError(
                "No Gemini model is available for this API key right now (daily free "
                "quota used up). Please try again tomorrow or use another API key."
            )
        raise AIServiceError(
            "All Gemini models are busy right now (high demand on Google's servers). "
            "This is temporary - please wait a minute and click the button again."
        )

    def _call_model(self, model: str, prompt: str, schema):
        """One Gemini request with JSON output that matches `schema`."""
        thinking = None
        if config.GEMINI_THINKING_LEVEL and model.startswith("gemini-3"):
            # thinking_level is only supported by Gemini 3 models.
            thinking = types.ThinkingConfig(thinking_level=config.GEMINI_THINKING_LEVEL)
        generation_config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=config.GEMINI_TEMPERATURE,
            response_mime_type="application/json",
            response_schema=schema,
            thinking_config=thinking,
        )
        response = self.client.models.generate_content(
            model=model, contents=prompt, config=generation_config
        )
        parsed = response.parsed
        if parsed is None and response.text:
            parsed = schema.model_validate_json(response.text)
        if parsed is None:
            raise AIServiceError("The AI model returned an empty response. Please try again.")
        return parsed

    # ------------------------------------------------------------------
    # Tool 2 - Research Paper Analyzer (LLM)
    # ------------------------------------------------------------------
    def _tool_analyze_paper(self) -> dict:
        if not self.document:
            raise ValueError("Please upload a research paper first.")
        prompt, truncated = build_analysis_prompt(self.document["pages"])
        result = self._generate(prompt, PaperAnalysis)
        analysis = clean_analysis(result.model_dump(), self.document["total_pages"])
        analysis["was_truncated"] = truncated
        analysis["model_used"] = self.model_name
        self.analysis = analysis
        self._log("Research Paper Analyzer", "LLM (Gemini)",
                  f"Structured summary generated with {self.model_name}"
                  + (" (long paper: middle pages skipped)" if truncated else ""))
        return analysis

    # ------------------------------------------------------------------
    # Tool 3 (retrieval) + Tool 4 (grounded answer)
    # ------------------------------------------------------------------
    def _tool_answer_question(self, question: str, history: list[dict] | None = None) -> dict:
        question = (question or "").strip()
        if not question:
            raise ValueError("Please type a question.")
        if not self.retriever:
            raise ValueError("Please upload a research paper first.")
        history = history or []

        # --- Tool 3: Context Retriever (Python) ---
        search_query = question
        # Short follow-ups ("explain it simply") reuse the previous question's topic.
        previous_questions = [m["content"] for m in history if m["role"] == "user"]
        if len(tokenize(question)) < 3 and previous_questions:
            search_query = question + " " + previous_questions[-1]
        passages = self.retriever.retrieve(search_query, top_k=config.TOP_K_CHUNKS)
        used_fallback = False
        if not passages:
            # Nothing matched: give the model the paper's opening (abstract) so it
            # can still answer general questions - or honestly say "not found".
            passages = self.retriever.first_chunks(3)
            used_fallback = True
        self._log("Context Retriever", "Python tool",
                  f"{'No keyword match - used abstract/introduction' if used_fallback else 'Found'} "
                  f"{len(passages)} passages from pages "
                  f"{sorted({p['page'] for p in passages})}")

        # --- Tool 4: Research Q&A (LLM) ---
        passage_text = "\n\n".join(
            f"[Passage {i} | Page {p['page']}]\n{p['text']}" for i, p in enumerate(passages, 1)
        )
        recent = history[-2 * config.CHAT_HISTORY_TURNS:]
        history_block = ""
        if recent:
            lines = [f"{m['role'].upper()}: {m['content'][:600]}" for m in recent]
            history_block = "EARLIER CONVERSATION (for context only):\n" + "\n".join(lines) + "\n\n"
        prompt = QA_PROMPT.format(
            history_block=history_block, passages=passage_text, question=question
        )
        result = self._generate(prompt, QAAnswer)

        # Safety check: only keep page numbers that were really in the passages.
        retrieved_pages = {p["page"] for p in passages}
        pages = sorted({p for p in result.pages if p in retrieved_pages})
        if result.found_in_paper and not pages:
            pages = sorted(retrieved_pages)
        if not result.found_in_paper:
            pages = []
        self._log("Research Q&A", "LLM (Gemini)",
                  "Grounded answer generated" if result.found_in_paper
                  else "Answer not found in paper - reported honestly")
        return {
            "answer": result.answer.strip(),
            "found_in_paper": result.found_in_paper,
            "pages": pages,
            "passages": passages,
        }

    # ------------------------------------------------------------------
    # Tool 5 - Report Generator (Python)
    # ------------------------------------------------------------------
    def _tool_report_txt(self) -> str:
        self._require_analysis()
        self._log("Report Generator", "Python tool", "TXT report created")
        return report_generator.build_txt_report(self.analysis, self.document)

    def _tool_report_pdf(self) -> bytes:
        self._require_analysis()
        self._log("Report Generator", "Python tool", "PDF report created")
        return report_generator.build_pdf_report(self.analysis, self.document)

    def _require_analysis(self):
        if not self.analysis:
            raise ValueError("Please generate the paper analysis first.")
