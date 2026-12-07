"""
app.py - ResearchMate AI (Streamlit user interface)

Run locally with:   streamlit run app.py

The UI only handles display and user input. All the real work is done by the
ResearchAgent (agent/research_agent.py), which chooses the right tool.
"""

from pathlib import Path

import pandas as pd
import streamlit as st

import config
from agent.research_agent import AIServiceError, ResearchAgent
from tools.paper_analyzer import SECTION_LABELS
from tools.pdf_extractor import PDFProcessingError

ASSETS = Path(__file__).parent / "assets"
LOGO_PATH = ASSETS / "logo.png"
SAMPLE_PAPER_PATH = ASSETS / "sample_paper.pdf"

PAGES = [
    "🏠 Dashboard",
    "📤 Upload Research Paper",
    "📑 Paper Analysis",
    "💬 Research Assistant Chat",
    "ℹ️ About Project",
]
SUGGESTED_QUESTIONS = [
    "What is the main objective of this paper?",
    "Explain the methodology.",
    "Which algorithms are used?",
    "What dataset is used?",
    "Explain the experimental results.",
    "What are the limitations?",
    "What future research is suggested?",
    "Explain this research in simple language.",
]

st.set_page_config(
    page_title=config.APP_NAME,
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "📚",
    layout="wide",
)

# A little CSS for the header and insight cards (kept minimal on purpose).
st.markdown(
    """
    <style>
      .rm-header {display:flex; align-items:center; gap:14px; padding:4px 0 2px 0;}
      .rm-title {font-size:1.9rem; font-weight:700; color:#1F5FBF; margin:0; line-height:1.1;}
      .rm-tagline {color:#55607A; margin:2px 0 0 0; font-size:0.98rem;}
      .rm-pill {display:inline-block; padding:3px 10px; border-radius:999px;
                font-size:0.8rem; font-weight:600; margin-right:6px;}
      .rm-ok {background:#E6F4EA; color:#1E7B34;}
      .rm-warn {background:#FFF4E5; color:#9A5B00;}
      .rm-info {background:#E8F0FB; color:#1F5FBF;}
      .rm-pages {color:#1F5FBF; font-size:0.82rem; font-weight:600;}
      .rm-chip {display:inline-block; background:#E8F0FB; color:#1F5FBF; border-radius:6px;
                padding:2px 8px; margin:2px 4px 2px 0; font-size:0.82rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------------------------------------------------------------------
# Session state: everything is kept in memory for this browser session only.
# ----------------------------------------------------------------------
def init_session():
    if "agent" not in st.session_state:
        st.session_state.agent = ResearchAgent(config.get_api_key())
    st.session_state.setdefault("nav", PAGES[0])
    st.session_state.setdefault("chat", [])
    st.session_state.setdefault("file_signature", None)
    st.session_state.setdefault("uploader_key", 0)
    st.session_state.setdefault("pending_question", None)


def clear_session():
    """Forget the paper, analysis and chat (nothing is stored on disk)."""
    uploader_key = st.session_state.get("uploader_key", 0) + 1
    st.session_state.clear()
    st.session_state.uploader_key = uploader_key  # resets the file uploader
    init_session()


def go_to(page_name: str):
    """Request a page change. Streamlit does not allow changing a widget's value
    after the widget is drawn, so we store the request and apply it at the start
    of the next run (in render_sidebar, before the navigation radio is created)."""
    st.session_state.next_nav = page_name


init_session()
agent: ResearchAgent = st.session_state.agent


# ----------------------------------------------------------------------
# Small display helpers
# ----------------------------------------------------------------------
def page_refs(pages) -> str:
    if not pages:
        return ""
    label = "Page" if len(pages) == 1 else "Pages"
    return f"<span class='rm-pages'>📄 {label} {', '.join(str(p) for p in pages)}</span>"


def show_section(section: dict):
    st.markdown(section["content"])
    if section["pages"]:
        st.markdown(page_refs(section["pages"]), unsafe_allow_html=True)


def load_paper(file_name: str, file_bytes: bytes):
    """Run Tool 1 through the agent and reset analysis/chat for the new paper."""
    try:
        with st.spinner("Extracting text from the PDF..."):
            agent.run("load_pdf", file_name=file_name, file_bytes=file_bytes)
        st.session_state.chat = []
        st.session_state.file_signature = (file_name, len(file_bytes))
        return True
    except PDFProcessingError as error:
        agent.document = None
        agent.retriever = None
        agent.analysis = None
        st.session_state.file_signature = None
        st.error(f"❌ {error}")
    except Exception:
        st.error("❌ Something went wrong while reading the PDF. Please try another file.")
    return False


def run_analysis():
    try:
        with st.spinner("Gemini is reading the paper and building a structured summary "
                        "(usually 20-60 seconds)..."):
            agent.run("analyze")
        st.success("✅ Analysis complete!")
    except (AIServiceError, ValueError) as error:
        st.error(f"❌ {error}")
    except Exception:
        st.error("❌ The analysis failed unexpectedly. Please try again.")


def report_downloads(key_prefix: str):
    """TXT and PDF download buttons (Tool 5)."""
    if not agent.analysis:
        st.info("Generate the paper analysis to enable report downloads.")
        return
    base_name = Path(agent.document["file_name"]).stem + "_analysis"
    col1, col2 = st.columns(2)
    try:
        col1.download_button("⬇️ Download TXT report", agent.run("report_txt"),
                             file_name=f"{base_name}.txt", mime="text/plain",
                             width="stretch", key=f"{key_prefix}_txt")
    except Exception:
        col1.error("Could not create the TXT report.")
    try:
        col2.download_button("⬇️ Download PDF report", agent.run("report_pdf"),
                             file_name=f"{base_name}.pdf", mime="application/pdf",
                             width="stretch", key=f"{key_prefix}_pdf")
    except Exception:
        col2.error("Could not create the PDF report.")


def need_paper() -> bool:
    """Show a friendly prompt when no paper is loaded. Returns True if missing."""
    if agent.document:
        return False
    st.info("No research paper loaded yet.")
    st.button("📤 Upload a research paper", on_click=go_to, args=(PAGES[1],), type="primary")
    return True


# ----------------------------------------------------------------------
# Header and sidebar
# ----------------------------------------------------------------------
def render_header():
    col_logo, col_text = st.columns([1, 12], vertical_alignment="center")
    if LOGO_PATH.exists():
        col_logo.image(str(LOGO_PATH), width=64)
    ai_pill = ("<span class='rm-pill rm-ok'>● AI assistant ready</span>" if agent.client
               else "<span class='rm-pill rm-warn'>● AI offline: API key missing</span>")
    paper_pill = ("<span class='rm-pill rm-info'>📄 Paper loaded</span>" if agent.document
                  else "<span class='rm-pill rm-warn'>No paper loaded</span>")
    analysis_pill = ("<span class='rm-pill rm-ok'>✓ Analysed</span>" if agent.analysis else "")
    col_text.markdown(
        f"<div class='rm-title'>{config.APP_NAME}</div>"
        f"<div class='rm-tagline'>{config.APP_TAGLINE}</div>"
        f"<div style='margin-top:6px'>{ai_pill}{paper_pill}{analysis_pill}</div>",
        unsafe_allow_html=True,
    )
    st.divider()


def render_sidebar():
    with st.sidebar:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), width=56)
        st.markdown(f"### {config.APP_NAME}")
        if "next_nav" in st.session_state:  # apply a page change requested by go_to()
            st.session_state.nav = st.session_state.pop("next_nav")
        st.radio("Navigation", PAGES, key="nav", label_visibility="collapsed")
        st.divider()
        if agent.document:
            st.caption("Current paper")
            st.markdown(f"**{agent.document['file_name']}**")
            st.caption(f"{agent.document['total_pages']} pages · "
                       f"{'analysed' if agent.analysis else 'not analysed yet'}")
        st.button("🧹 Clear Session", on_click=clear_session, width="stretch",
                  help="Remove the paper, analysis and chat from this session.")
        st.caption(f"Model: `{agent.model_name}`")
        if not agent.client:
            st.warning("Gemini API key not configured. PDF upload works, but AI "
                       "analysis and chat are disabled. See README → API key setup.")


# ----------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------
def page_dashboard():
    st.subheader("🏠 Research Dashboard")
    if not agent.document:
        st.markdown(
            "Welcome! ResearchMate AI helps you **understand research papers faster**.\n\n"
            "1. **Upload** a research paper (text-based PDF, up to 15 MB)\n"
            "2. **Analyse** it to get a structured summary with page references\n"
            "3. **Chat** with the paper - every answer cites its source pages\n"
            "4. **Download** your analysis as a TXT or PDF report"
        )
        st.button("📤 Upload a research paper", on_click=go_to, args=(PAGES[1],), type="primary")
        return

    doc = agent.document
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total pages", doc["total_pages"])
    c2.metric("Pages with text", doc["extracted_pages"])
    c3.metric("Analysis", "Done" if agent.analysis else "Pending")
    c4.metric("Chat questions", sum(1 for m in st.session_state.chat if m["role"] == "user"))
    st.markdown(f"**Uploaded paper:** `{doc['file_name']}`")

    analysis = agent.analysis
    if not analysis:
        st.info("The paper is loaded. Run the AI analysis to fill the dashboard.")
        if st.button("🔍 Analyse paper now", type="primary", disabled=agent.client is None):
            run_analysis()
            st.rerun()
        return

    st.markdown(f"### {analysis['title']}")
    st.markdown(analysis["simple_summary"])
    if analysis.get("keywords"):
        st.markdown("".join(f"<span class='rm-chip'>{k}</span>" for k in analysis["keywords"]),
                    unsafe_allow_html=True)
    if analysis.get("was_truncated"):
        st.caption("⚠️ Very long paper: some middle pages were not sent for the summary. "
                   "Use the chat to ask about specific sections.")

    st.markdown("#### Research insights")
    insights = [
        ("🎯 Research objective", "objectives"),
        ("🧪 Methodology", "methodology"),
        ("⚙️ Algorithms used", "algorithms_techniques"),
        ("🗂️ Dataset", "dataset"),
        ("💡 Key findings", "main_findings"),
        ("⚠️ Limitations (author-stated)", "author_limitations"),
        ("🚀 Future directions", "future_directions"),
    ]
    left, right = st.columns(2)
    for index, (label, key) in enumerate(insights):
        with (left if index % 2 == 0 else right).container(border=True):
            st.markdown(f"**{label}**")
            show_section(analysis[key])

    if analysis.get("algorithms_table"):
        st.markdown("#### Algorithms and techniques")
        st.dataframe(pd.DataFrame(analysis["algorithms_table"]).rename(
            columns={"name": "Name", "role": "Role in the study", "page": "Page"}),
            hide_index=True, width="stretch")
    if analysis.get("results_table"):
        st.markdown("#### Key quantitative results")
        st.dataframe(pd.DataFrame(analysis["results_table"]).rename(
            columns={"metric": "Metric", "value": "Value", "context": "Context", "page": "Page"}),
            hide_index=True, width="stretch")

    st.markdown("#### 📥 Reports")
    report_downloads("dash")


def page_upload():
    st.subheader("📤 Upload Research Paper")
    st.caption(f"Text-based PDF only · maximum {config.MAX_FILE_SIZE_MB} MB · "
               f"up to {config.MAX_PAGES} pages. The file stays in memory for this session "
               "only and is never saved on the server.")

    uploaded = st.file_uploader("Choose a research paper (PDF)", type=["pdf"],
                                key=f"uploader_{st.session_state.uploader_key}")
    if uploaded is not None:
        file_bytes = uploaded.getvalue()
        if st.session_state.file_signature != (uploaded.name, len(file_bytes)):
            if load_paper(uploaded.name, file_bytes):
                st.toast(f"✅ Loaded {uploaded.name}")
                st.rerun()  # refresh header/sidebar with the new paper's status
    elif SAMPLE_PAPER_PATH.exists() and not agent.document:
        st.markdown("No paper at hand? Try the built-in demo paper:")
        if st.button("📄 Load sample paper"):
            if load_paper(SAMPLE_PAPER_PATH.name, SAMPLE_PAPER_PATH.read_bytes()):
                st.toast("✅ Loaded the sample paper")
                st.rerun()

    if not agent.document:
        return

    doc = agent.document
    st.markdown("#### Document information")
    c1, c2, c3 = st.columns(3)
    c1.metric("Total pages", doc["total_pages"])
    c2.metric("Pages with text", doc["extracted_pages"])
    c3.metric("Characters extracted", f"{doc['total_chars']:,}")
    st.markdown(f"**File:** `{doc['file_name']}`")
    if doc["metadata"]["title"]:
        st.markdown(f"**PDF metadata title:** {doc['metadata']['title']}")
    if doc["has_empty_pages"]:
        st.warning("Some pages have no extractable text (for example full-page figures or "
                   "scanned pages). Those pages are skipped.")

    with st.expander("🔎 Page-by-page extraction details"):
        rows = [{"Page": p["page_number"], "Characters": p["char_count"],
                 "Status": "Text extracted" if p["char_count"] >= 20 else "No text",
                 "Preview": p["text"][:120].replace("\n", " ")} for p in doc["pages"]]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    st.markdown("#### Next step")
    if agent.analysis:
        st.success("This paper has already been analysed.")
        st.button("📑 View analysis", on_click=go_to, args=(PAGES[2],))
    elif st.button("🔍 Analyse paper with AI", type="primary", disabled=agent.client is None):
        run_analysis()
        if agent.analysis:
            go_to(PAGES[2])
            st.rerun()


def page_analysis():
    st.subheader("📑 Paper Analysis")
    if need_paper():
        return
    analysis = agent.analysis
    if not analysis:
        st.info("This paper has not been analysed yet.")
        if st.button("🔍 Analyse paper with AI", type="primary", disabled=agent.client is None):
            run_analysis()
            st.rerun()
        return

    st.markdown(f"## {analysis['title']}")
    st.caption(f"Generated by {analysis.get('model_used', 'Gemini')} from "
               f"`{agent.document['file_name']}` · page references point to the original PDF")
    with st.container(border=True):
        st.markdown("**In simple words**")
        st.markdown(analysis["simple_summary"])

    for number, (key, label) in enumerate(SECTION_LABELS, start=1):
        # Keep the most important sections open by default.
        expanded = key in {"abstract", "objectives", "methodology", "main_findings"}
        with st.expander(f"{number}. {label}", expanded=expanded):
            show_section(analysis[key])
        if key == "author_limitations":
            with st.expander("🤖 AI-generated observations (not stated by the authors)"):
                st.warning(analysis["ai_observations"])

    st.markdown("### 📥 Download report")
    report_downloads("analysis")
    if st.button("🔄 Re-run analysis"):
        run_analysis()
        st.rerun()


def answer_question(question: str):
    """Add the question to the chat and ask the agent (Tools 3 + 4)."""
    history = list(st.session_state.chat)
    st.session_state.chat.append({"role": "user", "content": question})
    try:
        with st.spinner("Searching the paper and writing an answer..."):
            result = agent.run("ask", question=question, history=history)
        st.session_state.chat.append({
            "role": "assistant", "content": result["answer"], "pages": result["pages"],
            "found": result["found_in_paper"], "passages": result["passages"],
        })
    except (AIServiceError, ValueError) as error:
        st.session_state.chat.append({"role": "assistant", "content": f"⚠️ {error}",
                                      "pages": [], "found": False, "passages": [], "error": True})
    except Exception:
        st.session_state.chat.append({"role": "assistant",
                                      "content": "⚠️ Something went wrong. Please try again.",
                                      "pages": [], "found": False, "passages": [], "error": True})


def page_chat():
    st.subheader("💬 Research Assistant Chat")
    if need_paper():
        return
    if not agent.client:
        st.warning("Chat needs a Gemini API key. Add GEMINI_API_KEY and restart the app.")
        return

    top_left, top_right = st.columns([4, 1])
    top_left.caption(f"Asking about: **{agent.document['file_name']}** · answers use only "
                     "this paper and cite their pages.")
    if top_right.button("🗑️ Clear chat", width="stretch"):
        st.session_state.chat = []
        st.rerun()

    if not st.session_state.chat:
        st.markdown("**Try a question:**")
        cols = st.columns(4)
        for index, question in enumerate(SUGGESTED_QUESTIONS):
            if cols[index % 4].button(question, key=f"sq_{index}", width="stretch"):
                st.session_state.pending_question = question
                st.rerun()

    for message in st.session_state.chat:
        with st.chat_message(message["role"], avatar="🧑‍🎓" if message["role"] == "user" else "📚"):
            st.markdown(message["content"])
            if message["role"] == "assistant" and not message.get("error"):
                if message["found"] and message["pages"]:
                    st.markdown("Source: " + page_refs(message["pages"]), unsafe_allow_html=True)
                elif not message["found"]:
                    st.caption("ℹ️ Not found in the uploaded paper - no page reference.")
                if message.get("passages"):
                    with st.expander("View retrieved passages"):
                        for passage in message["passages"]:
                            st.markdown(f"**Page {passage['page']}**")
                            st.caption(passage["text"][:700] + ("..." if len(passage["text"]) > 700 else ""))

    typed = st.chat_input("Ask a question about the paper...")
    question = typed or st.session_state.pending_question
    st.session_state.pending_question = None
    if question is not None:
        if not question.strip():
            st.warning("Please type a question first.")
        else:
            answer_question(question.strip())
            st.rerun()


def page_about():
    st.subheader("ℹ️ About ResearchMate AI")
    st.markdown(
        "**ResearchMate AI** is an AI agent that reads a research paper (PDF), produces a "
        "structured, page-referenced summary and answers questions grounded in the paper. "
        "It is built with **Python, Streamlit, PyMuPDF and Google Gemini**."
    )
    st.markdown("#### Agent tools")
    st.dataframe(pd.DataFrame([
        {"Tool": "1. PDF Extractor", "Type": "Python (deterministic)", "Library": "PyMuPDF",
         "Job": "Validate the PDF and extract text page by page"},
        {"Tool": "2. Research Paper Analyzer", "Type": "LLM", "Library": "Gemini (google-genai)",
         "Job": "Structured 15-part summary with page references (JSON output)"},
        {"Tool": "3. Context Retriever", "Type": "Python (deterministic)", "Library": "BM25 keyword search",
         "Job": "Find the passages most relevant to a question"},
        {"Tool": "4. Research Q&A", "Type": "LLM", "Library": "Gemini (google-genai)",
         "Job": "Answer using only the retrieved passages and cite pages"},
        {"Tool": "5. Report Generator", "Type": "Python (deterministic)", "Library": "reportlab",
         "Job": "Create TXT and PDF reports"},
    ]), hide_index=True, width="stretch")
    st.markdown("#### Workflow")
    st.code("Upload PDF → PDF Extractor → Chunking & indexing → Research Paper Analyzer (Gemini)\n"
            "Question → Context Retriever → Research Q&A (Gemini) → Answer + page references\n"
            "Analysis → Report Generator → TXT / PDF download", language=None)
    st.markdown("#### Agent activity in this session")
    if agent.activity_log:
        st.dataframe(pd.DataFrame(agent.activity_log).rename(
            columns={"tool": "Tool", "kind": "Type", "detail": "Details"}),
            hide_index=True, width="stretch")
    else:
        st.caption("No tools have run yet.")
    st.markdown("#### Limitations")
    st.markdown(
        "- Scanned (image-only) PDFs are not supported (no OCR).\n"
        "- Tables, figures and equations are read as plain text only.\n"
        "- Keyword retrieval can miss passages that use different wording.\n"
        "- AI output can contain mistakes - always verify with the page references.\n"
        "- The free Gemini tier has rate limits."
    )
    st.caption(f"{config.APP_NAME} v{config.APP_VERSION}")


# ----------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------
render_sidebar()
render_header()
{
    PAGES[0]: page_dashboard,
    PAGES[1]: page_upload,
    PAGES[2]: page_analysis,
    PAGES[3]: page_chat,
    PAGES[4]: page_about,
}[st.session_state.nav]()
