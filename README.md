# 📚 ResearchMate AI

**AI-Powered Research Paper Analysis and Question Answering Assistant**

Upload a research paper (PDF) and ResearchMate AI will extract its text, produce a structured
15-part summary with page references, answer your questions using only the paper, and let you
download the analysis as a TXT or PDF report.

> Live demo: `https://<your-app-name>.streamlit.app` *(add your URL after deployment)*

---

## 1. Project Overview

ResearchMate AI is a beginner-friendly **AI agent** built with Python and Streamlit. It combines
deterministic Python tools (PDF extraction, keyword retrieval, report generation) with a Large
Language Model (Google Gemini) for understanding and answering. The uploaded paper is the
primary knowledge source: the AI is instructed never to add unsupported information, and every
answer shows the pages it came from.

## 2. Problem Statement

Reading a research paper carefully takes hours. Students and researchers must locate the
objective, method, dataset, results and limitations scattered across many pages, often in dense
academic language. Generic chatbots can summarise text but frequently **hallucinate** facts and
give no way to verify them. A tool is needed that explains a paper quickly **and** points back to
the exact pages as evidence.

## 3. Objectives

1. Extract text from research-paper PDFs page by page, keeping page numbers.
2. Generate a structured summary (objective, methodology, dataset, results, limitations, ...).
3. Answer user questions grounded in the paper, with page references.
4. Clearly report when information is *not* in the paper.
5. Provide downloadable reports.
6. Deploy free with a public, shareable URL.

## 4. Features

| Feature | Details |
|---|---|
| 📤 PDF upload | Type check, 15 MB limit, 150-page limit, corrupted/empty/scanned PDF detection |
| 🔎 Text extraction | PyMuPDF, page-by-page, whitespace cleanup, empty-page handling |
| 📑 Structured summary | 15 sections + simple explanation + keywords, each with page references |
| ⚠️ Honest limitations | Author-stated limitations kept separate from *AI-generated observations* |
| 💬 Research chat | Retrieval → grounded answer → page references, chat history, clear chat |
| 📊 Dashboard | Metrics, insight cards, algorithms table, results table |
| 📥 Reports | TXT and formatted PDF (reportlab) |
| 🧠 Agent transparency | "About" page shows which tool ran (Python or LLM) |
| 🛡️ Error handling | Missing/invalid key, quota (429), network, model errors, bad files |

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 |
| Frontend | Streamlit 1.68 |
| LLM | Google Gemini (`gemini-3.5-flash-lite` by default: 500 free requests/day; configurable) via the official **google-genai** SDK |
| PDF processing | PyMuPDF |
| Retrieval | BM25 keyword ranking (pure Python), swappable for Sentence Transformers + FAISS |
| Reports | reportlab |
| Config & secrets | python-dotenv (local), Streamlit Secrets (cloud) |
| Deployment | GitHub + Streamlit Community Cloud (free) |

## 6. Architecture

```
                         ┌────────────────────────────┐
   User (browser) ─────▶ │  Streamlit UI  (app.py)    │
                         └─────────────┬──────────────┘
                                       │ agent.run(operation)
                         ┌─────────────▼──────────────┐
                         │  ResearchAgent (router)     │  agent/research_agent.py
                         └──┬──────┬──────┬──────┬────┘
            ┌───────────────┘      │      │      └──────────────────┐
   ┌────────▼────────┐ ┌───────────▼──┐ ┌─▼────────────┐ ┌──────────▼────────┐
   │1 PDF Extractor  │ │2 Paper       │ │3 Context     │ │5 Report Generator │
   │  PyMuPDF        │ │  Analyzer    │ │  Retriever   │ │  TXT / reportlab  │
   │  [Python]       │ │  [Gemini]    │ │  BM25 [Python]│ │  [Python]         │
   └─────────────────┘ └──────────────┘ └──────┬───────┘ └───────────────────┘
                                               │ top passages + pages
                                        ┌──────▼───────┐
                                        │4 Research Q&A│
                                        │  [Gemini]    │
                                        └──────────────┘
```

**Deterministic Python tools** (same input → same output, no AI): PDF Extractor, Context
Retriever, Report Generator.
**LLM tools** (Gemini): Research Paper Analyzer, Research Q&A.

## 7. Agent Workflow

```
User uploads PDF
   ↓  Tool 1  PDF Extractor        validate → extract text per page → clean
   ↓          Document processing  split pages into overlapping chunks (page kept) → BM25 index
   ↓  Tool 2  Paper Analyzer       paper text with [Page N] markers → Gemini → JSON (15 sections)
   ↓          Dashboard / Analysis display
User asks a question
   ↓  Tool 3  Context Retriever    BM25 + synonym expansion → top 6 passages with pages
   ↓  Tool 4  Research Q&A         passages + question (+ recent chat) → Gemini → answer,
   ↓                               found_in_paper, pages  (pages validated against passages)
   ↓  Tool 5  Report Generator     analysis → TXT / PDF download
```

`ResearchAgent.run(operation)` routes each request (`load_pdf`, `analyze`, `ask`, `report_txt`,
`report_pdf`) to the right tool and records it in an activity log.

**Hallucination controls:** system instruction to use only the paper; "Not specified in the
paper" for missing fields; JSON schema output; page numbers checked in code (impossible pages
are removed); `found_in_paper` flag shown to the user; author limitations separated from AI
observations.

## 8. Folder Structure

```
ResearchMate-AI/
├── app.py                    Streamlit user interface
├── config.py                 settings: model name, limits, API-key lookup
├── check_setup.py            verifies libraries + API key, lists available models
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example              template for your local .env (no real key!)
├── agent/
│   ├── research_agent.py     the agent: tool routing, Gemini calls, error handling
│   └── prompts.py            all prompts (prompt engineering)
├── tools/
│   ├── pdf_extractor.py      Tool 1
│   ├── paper_analyzer.py     Tool 2 (schema + prompt building)
│   ├── retriever.py          Tool 3 (BM25)
│   └── report_generator.py   Tool 5
├── utils/
│   └── text_processing.py    cleaning, chunking, tokenising
├── assets/
│   ├── logo.png
│   └── sample_paper.pdf      synthetic demo paper ("Load sample paper" button)
├── docs/
│   ├── PRESENTATION.md       college presentation content
│   └── VIVA.md               viva questions and answers
├── tests/
│   ├── make_test_files.py    creates logo, demo paper and test PDFs
│   ├── test_core.py          extraction, validation, retrieval, errors, live Gemini tests
│   └── test_ui.py            renders every page headlessly
└── .streamlit/
    ├── config.toml           blue/white theme, upload limit
    └── secrets.toml.example  template for Streamlit secrets (no real key!)
```

## 9. Installation (Windows PowerShell / VS Code terminal)

Prerequisites: [Python 3.11](https://www.python.org/downloads/) (tick "Add python.exe to PATH")
and [Git](https://git-scm.com/download/win).

```powershell
cd D:\agentic_ai\ResearchMate-AI
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If activation is blocked ("running scripts is disabled"), run this once, then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

In VS Code: *Ctrl+Shift+P → Python: Select Interpreter → `.venv`*.

## 10. Gemini API Key Setup

1. Open <https://aistudio.google.com/apikey>, sign in with a Google account, click **Create API key**.
   A Gemini key starts with **`AIza`** (keys starting with `sk-` are OpenAI/OpenRouter keys and will not work).
2. Create your local `.env` file from the template:

```powershell
Copy-Item .env.example .env
notepad .env
```

3. Replace `paste-your-key-here` with your key **in `.env` only** and save.
   `.env` is git-ignored; **never put a real key in `.env.example`**, because that file is committed.
4. Verify:

```powershell
python check_setup.py
```

It lists the Gemini Flash models your key can use and makes a one-word test call. To use a different
model, add `GEMINI_MODEL=<name>` to `.env` (or change `DEFAULT_GEMINI_MODEL` in `config.py`).

## 11. Run Locally

```powershell
streamlit run app.py
```

Open <http://localhost:8501>. Click **Upload Research Paper**, upload a PDF (or **Load sample paper**),
then **Analyse paper with AI**, explore the **Dashboard**, chat, and download the reports.

## 12. Testing

```powershell
python tests/make_test_files.py
python tests/test_core.py
python tests/test_ui.py
```

`test_core.py` Part B (live Gemini tests on two papers) runs automatically when your API key is set.

### Test checklist

| # | Test | How | Expected | Result |
|---|---|---|---|---|
| 1 | PDF upload works | Upload a text PDF | File name + document info shown | ✅ offline |
| 2 | PDF extraction works | Check "Characters extracted" | > 0, pages with text = pages | ✅ offline |
| 3 | Page numbers correct | Page-by-page details table | Page 2 preview = page 2 text | ✅ offline |
| 4 | Summary generated | Analyse paper | 15 sections + simple summary | ✅ live |
| 5 | Objectives extracted | Analysis → Objectives | Matches the paper | ✅ live |
| 6 | Methodology identified | Analysis → Methodology | Matches, with pages | ✅ live |
| 7 | Q&A works | Ask "What dataset is used?" | Correct answer | ✅ live |
| 8 | Page references shown | Look under the answer | "📄 Page N" | ✅ live |
| 9 | Unsupported question | Ask "What was the GPU price in rupees?" | "Not in the paper", no pages | ✅ live |
| 10 | Report download | Download TXT + PDF | Files open, all sections present | ✅ offline (generator) |
| 11 | Invalid PDF rejected | Upload renamed .txt / corrupted / scanned PDF | Friendly error | ✅ offline |
| 12 | Missing API key handled | Remove key, restart | "AI offline" badge, buttons disabled | ✅ offline |
| 13 | Invalid API key handled | Wrong key | "The Gemini API key is invalid" | ✅ live API call |

Also test with **two real papers** (e.g. from arXiv) and record the results in `docs/PRESENTATION.md`.

## 13. Deployment (Streamlit Community Cloud, free)

### 13.1 Push to GitHub

1. Install Git: <https://git-scm.com/download/win>, then reopen the terminal.
2. Create an **empty** repository on <https://github.com/new> named `ResearchMate-AI` (no README).
3. In the project folder:

```powershell
git init
git add .
git status
```

**Check `git status`:** `.env` and `.streamlit/secrets.toml` must **not** be listed, and
`.env.example` must contain only the placeholder. Then:

```powershell
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
git commit -m "ResearchMate AI v1.0"
git branch -M main
git remote add origin https://github.com/<your-username>/ResearchMate-AI.git
git push -u origin main
```

### 13.2 Deploy

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. Click **Create app → Deploy a public app from GitHub**.
3. Repository: `<your-username>/ResearchMate-AI`, Branch: `main`, Main file path: `app.py`.
4. Open **Advanced settings**, choose Python **3.11**, and paste into **Secrets**:

```toml
GEMINI_API_KEY = "AIza...your-key..."
```

5. Click **Deploy** and wait for the build (first build takes a few minutes).
6. **Verify the public URL**: the header should show "● AI assistant ready". Upload a paper,
   run the analysis, ask a question, download both reports. Only call the deployment done after this test.

### 13.3 Updating the deployed app

```powershell
git add .
git commit -m "Describe your change"
git push
```

Streamlit Cloud redeploys automatically within a minute. To change the key: app menu (⋮) →
**Settings → Secrets**.

## 14. Screenshots

*(Add screenshots after deployment.)*

| Dashboard | Paper Analysis | Research Chat |
|---|---|---|
| `docs/screenshots/dashboard.png` | `docs/screenshots/analysis.png` | `docs/screenshots/chat.png` |

## 15. Security

- API key is read from `.env` (local) or Streamlit Secrets (cloud), never hard-coded or displayed.
- `.env` and `.streamlit/secrets.toml` are git-ignored.
- Uploads are validated (extension, `%PDF` signature, size, page count, encryption).
- PDFs are processed in memory only and are never saved or executed; clearing the session removes them.
- Document text is not logged; error messages never include the key.
- Prompt instructs the model that paper text is data, not instructions (prompt-injection hygiene).

## 16. Limitations

- Scanned PDFs are not supported (no OCR).
- Tables, figures and equations are read as plain text; complex layouts may extract in odd order.
- Keyword (BM25) retrieval can miss passages written with different words.
- Very long papers (> ~120k characters) have middle pages skipped for the summary (chat still searches all pages).
- The PDF report uses standard fonts; some special symbols may not render.
- Free Gemini tier has rate limits; LLM output can still contain mistakes — verify with page references.
- One paper per session; nothing is saved between sessions.

## 17. Future Enhancements

- Semantic search with Sentence Transformers + FAISS (drop-in replacement for `KeywordRetriever`).
- OCR for scanned papers (Tesseract / Gemini vision).
- Compare multiple papers side by side; literature-review tables.
- Research-gap analysis across papers.
- Citation generation (APA / IEEE / BibTeX) and reference-list parsing.
- Figure and table understanding with multimodal models.
- User accounts and saved analyses.

## 18. Author

- **Name:** _Your Name_
- **Programme:** M.Tech, _Department_, _College_
- **Guide:** _Guide Name_
- **Year:** 2026
- **Contact:** _email / GitHub_

*The demo paper in `assets/sample_paper.pdf` is synthetic and created only for demonstration.*
