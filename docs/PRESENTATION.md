# ResearchMate AI — College Project Presentation

*Suggested deck: 10 slides, about 10 minutes plus a live demo.*

---

## Slide 1 — Title

**ResearchMate AI: AI-Powered Research Paper Analysis and Question Answering Assistant**
Name · Roll No. · M.Tech (Dept.) · Guide · College · 2026

---

## Slide 2 — Introduction: What is ResearchMate AI?

- A web application that **reads a research paper (PDF)** and helps you understand it.
- Produces a **structured summary**: objective, methodology, dataset, results, limitations, future work.
- Lets you **chat with the paper**; every answer cites the **page numbers** it came from.
- Built as a simple **AI agent**: Python tools + Google Gemini LLM, Streamlit UI, deployed free on the web.

---

## Slide 3 — Problem Statement

- Reading one paper properly takes **2–4 hours**; a literature survey needs dozens of papers.
- Key information (dataset, metrics, limitations) is **scattered** across sections.
- Academic language is **dense** for beginners.
- General chatbots **hallucinate** and give **no evidence** to check their claims.

**Need:** a fast assistant that explains a paper *and* points back to the exact pages as proof.

---

## Slide 4 — Objectives

1. Extract text from PDF papers page by page with correct page numbers.
2. Generate a 15-part structured summary in simple academic English.
3. Answer questions using only the paper, with page references.
4. Say honestly when the paper does not contain the answer.
5. Separate author-stated limitations from AI observations.
6. Provide TXT/PDF reports and a free public deployment.

---

## Slide 5 — Methodology (how the AI processes a paper)

1. **Validation**: file type, `%PDF` signature, size ≤ 15 MB, ≤ 150 pages, encryption, scanned detection.
2. **Extraction**: PyMuPDF reads text page by page; cleaning removes extra whitespace and joins hyphenated words.
3. **Chunking**: each page is split into ~1,500-character overlapping chunks; each chunk remembers its page.
4. **Indexing**: BM25 keyword index with a small research-term synonym list.
5. **Analysis (LLM)**: full text with `[Page N]` markers → Gemini → JSON matching a fixed schema.
6. **Q&A (RAG)**: question → top 6 chunks → Gemini answers only from them → pages validated in code.
7. **Reports**: Python builds TXT and PDF (reportlab).

---

## Slide 6 — Architecture

```
Streamlit UI  →  ResearchAgent (router)
                   ├─ Tool 1 PDF Extractor     [Python, PyMuPDF]
                   ├─ Tool 2 Paper Analyzer    [LLM, Gemini]
                   ├─ Tool 3 Context Retriever [Python, BM25]
                   ├─ Tool 4 Research Q&A      [LLM, Gemini]
                   └─ Tool 5 Report Generator  [Python, reportlab]
```

- **Frontend:** Streamlit, with sidebar navigation, dashboard, chat, and downloads.
- **PDF extraction:** PyMuPDF.
- **AI model:** Gemini Flash through the official `google-genai` SDK, using structured JSON output.
- **Retrieval:** BM25 keyword search, which can be swapped for semantic search later.
- **Deployment:** GitHub + Streamlit Community Cloud. The key is kept in Streamlit Secrets.

---

## Slide 7 — Results

*Fill this table with your own outputs after running `python tests/test_core.py` with an API key
and testing two real papers in the app. Use only real outputs here.*

| Test | Paper 1: ______ | Paper 2: ______ |
|---|---|---|
| Pages / pages with text | | |
| Analysis time (s) | | |
| Objective extracted correctly? | | |
| Methodology identified correctly? | | |
| Dataset identified correctly? | | |
| Q&A "What dataset is used?" correct + page ref? | | |
| Unsupported question reported as "not in paper"? | | |
| TXT / PDF reports downloaded? | | |

Automated test results already verified during development:

- **18/18 core checks:**
  - extraction and page numbers
  - rejection of wrong-type, empty, renamed, corrupted, scanned and oversized files
  - retrieval accuracy
  - missing-key, empty-question and invalid-key handling
  - the key is never shown in errors
- **8/8 UI checks:** every page renders, and the TXT and PDF reports generate.

Add screenshots: dashboard, analysis, a chat answer with page references.

---

## Slide 8 — Limitations

- No OCR, so scanned PDFs are rejected with an explanation.
- Tables, figures and equations are treated as plain text.
- Keyword retrieval misses passages that use different words (synonyms).
- Very long papers: the summary skips middle pages (chat still searches everything).
- The free API tier has rate limits, and the LLM can still make mistakes. Page references let users verify.
- One paper at a time, with no saved history.

---

## Slide 9 — Future Scope

- **Semantic search:** Sentence Transformers embeddings + FAISS vector index, so it finds meaning, not just words.
- **Multiple paper comparison:** side-by-side tables of methods, datasets and results.
- **Research gap analysis:** detect what is not yet studied across a set of papers.
- **Citation generation:** APA/IEEE/BibTeX for the paper and its references.
- **OCR and figure understanding:** with multimodal models.

---

## Slide 10 — Conclusion and Demo

ResearchMate AI turns hours of reading into minutes, while staying **grounded** in the paper and
**verifiable** through page references.

**Live demo script (3 minutes):**

1. Open the public URL and point out the "AI assistant ready" badge.
2. Upload a real paper and show the page count and extraction details.
3. Click *Analyse*, then show the dashboard cards and tables.
4. Open the Paper Analysis page. Point out the page references and the separate *AI observations*.
5. In the chat, ask "What dataset is used?" and show the page reference and retrieved passages.
6. Ask an unrelated question, such as "What was the GPU price?", and show the honest "not in the paper" answer.
7. Download the PDF report.
8. On the About page, show the agent activity log: which steps were Python and which were LLM.

Thank you. Questions?
