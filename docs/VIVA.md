# ResearchMate AI — Viva Questions and Answers

**1. What is an AI agent, and why is ResearchMate AI an agent?**
An AI agent is a program that receives a goal, chooses actions (tools) to reach it and produces a
result. ResearchMate AI has a `ResearchAgent` that routes each request (load PDF, analyse, ask,
report) to one of five tools: three plain Python tools and two that call Gemini. It also logs every
step. It is a simple single-agent design, chosen on purpose for reliability.

**2. What is a Large Language Model (LLM)?**
An LLM is a neural network (a Transformer) trained on huge amounts of text to predict the next
token. Because of that training it can summarise, explain and answer questions. We use Google's
Gemini Flash, a fast and low-cost model.

**3. How do you use the Gemini API?**
We use the official `google-genai` Python SDK. We create `genai.Client(api_key=...)` and call
`client.models.generate_content(model, contents, config)`. The config holds a system instruction
and a JSON response schema (Pydantic models), so the answer comes back as structured data. The model
name is stored in `config.py`, with automatic fallbacks if it is not available.

**4. What is prompt engineering? Give examples from your project.**
Prompt engineering means designing the instructions given to the LLM to get reliable output. We
use:
- a system role ("careful academic research assistant")
- strict rules: use only the paper, write "Not specified in the paper" when information is missing, cite `[Page N]`
- a fixed JSON schema
- separate fields for author limitations and AI observations
- an instruction to treat the paper text as data, not as instructions

**5. How does PDF text extraction work?**
PyMuPDF opens the PDF from memory and reads the text of each page with `page.get_text()`. We clean
the text by joining hyphenated words and collapsing spaces, and we store `{page_number, text}` for
every page. Pages with almost no text are counted as empty. If no page has text, the PDF is treated
as scanned.

**6. Where is NLP used in this project?**
- Text cleaning
- Tokenisation
- Stop-word removal and simple stemming
- Keyword ranking with BM25
- Query expansion with synonyms

On top of these, the LLM handles summarisation, information extraction and question answering.

**7. What is Retrieval-Augmented Generation (RAG)?**
RAG means first retrieving relevant text from a knowledge source, then giving that text to the LLM
so it generates an answer based on it. Our Q&A tool works this way: BM25 finds the top six passages
from the paper, and Gemini answers using only those passages.

**8. How does your context retrieval work?**
Each page is split into overlapping chunks of about 1,500 characters, and every chunk keeps its page
number. For a question, we tokenise it, add research synonyms (for example dataset → corpus,
benchmark), and score every chunk with BM25. BM25 is based on term frequency, inverse document
frequency and chunk length. The top chunks are sent to Gemini. If nothing matches, we send the
abstract or introduction, and the model must say if the answer is missing.

**9. What are hallucinations, and how do you reduce them?**
A hallucination is a confident but false or unsupported statement from an LLM. We reduce it with:
- grounding (RAG)
- strict prompt rules
- the phrase "Not specified in the paper" for missing information
- structured JSON output
- a `found_in_paper` flag
- page numbers checked in code (impossible pages are removed)
- separate labelling of AI observations

We also show the retrieved passages so the user can verify the answer.

**10. Why Python?**
Python has the best ecosystem for AI and document processing: the official Gemini SDK, PyMuPDF,
reportlab, pandas and Streamlit. It is readable, which keeps the code beginner-friendly.

**11. What is Streamlit, and why did you use it?**
Streamlit is a Python library that turns a script into a web app, with no HTML or JavaScript needed.
It reruns the script on every interaction and keeps data in `st.session_state`. It provides
ready-made widgets such as file uploaders, chat messages, metrics and download buttons. It also
offers free hosting on Streamlit Community Cloud.

**12. How is the API integrated safely, and how are API errors handled?**
The key is loaded from `.env` locally (python-dotenv) or from Streamlit Secrets in the cloud, never
hard-coded. Every Gemini call goes through one helper function that maps errors to friendly messages:
- 400/401/403: invalid key
- 429: quota or rate limit
- 404: model not available, so the next fallback model is tried
- 5xx: retried once
- network errors: "check your connection"

Users never see Python tracebacks or the key.

**13. How are page references produced, and why are they reliable?**
Extraction keeps page numbers, and chunks never cross pages, so every passage has an exact page.
The LLM is asked to return the pages it used. The code keeps only pages that were actually in the
retrieved passages, or that exist in the PDF for summaries. So a reference always points to real
text.

**14. What security measures did you implement?**
- Secrets are kept out of the code and out of Git (`.gitignore`).
- Uploads are validated: extension, `%PDF` signature, 15 MB size limit, page limit and encryption check.
- Files are processed in memory only and never saved or executed.
- Document text is not logged.
- Error messages never include the key.
- The session can be cleared.
- The prompt treats paper text as data, which guards against prompt injection.

**15. What future enhancements are possible?**
- Semantic retrieval with Sentence Transformers + FAISS
- OCR for scanned papers
- Comparing multiple papers
- Automatic research-gap analysis
- Citation generation (APA/IEEE/BibTeX)
- Figure and table understanding with multimodal models
- Saved user history

---

### Quick definitions to remember

- **Token:** a piece of a word that the LLM reads and writes.
- **Context window:** the maximum text an LLM can read at once. This is why we chunk and retrieve.
- **BM25:** a keyword-ranking formula that combines TF, IDF and length normalisation.
- **Embedding:** a vector that represents meaning. It is used in semantic search (future work).
- **Deterministic vs LLM tool:** a deterministic tool always gives the same output for the same input. An LLM output can vary.
