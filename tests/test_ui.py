"""
tests/test_ui.py - Renders every page of the Streamlit app headlessly.

Uses Streamlit's built-in AppTest with a pre-filled analysis, so the display
code (dashboard, analysis, chat, reports) is tested without calling Gemini.

Run:  python tests/test_ui.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from streamlit.testing.v1 import AppTest  # noqa: E402

from agent.research_agent import ResearchAgent  # noqa: E402
from tools.paper_analyzer import SECTION_LABELS  # noqa: E402

SAMPLE = ROOT / "assets" / "sample_paper.pdf"


def fake_analysis() -> dict:
    """An analysis dict shaped exactly like the real Gemini output."""
    analysis = {key: {"content": f"Example text for {label}.", "pages": [1, 2]}
                for key, label in SECTION_LABELS}
    analysis["future_directions"] = {"content": "Not specified in the paper", "pages": []}
    analysis.update({
        "title": "LeafLite <test> & title",  # special characters must not break PDF
        "ai_observations": "AI observation: only two crops were studied.",
        "algorithms_table": [{"name": "CNN", "role": "classifier", "page": 2},
                             {"name": "Distillation", "role": "training", "page": None}],
        "results_table": [{"metric": "Accuracy", "value": "94.2%", "context": "test set", "page": 3}],
        "keywords": ["CNN", "plant disease"],
        "simple_summary": "A small neural network that spots leaf diseases on cheap phones.",
        "was_truncated": False,
        "model_used": "test-model",
    })
    return analysis


def make_agent() -> ResearchAgent:
    agent = ResearchAgent(api_key="dummy-key-not-used")
    agent.run("load_pdf", file_name=SAMPLE.name, file_bytes=SAMPLE.read_bytes())
    agent.analysis = fake_analysis()
    return agent


CHAT = [
    {"role": "user", "content": "What dataset is used?"},
    {"role": "assistant", "content": "LeafScan-5K with 5,000 images.", "pages": [2], "found": True,
     "passages": [{"page": 2, "text": "We use LeafScan-5K ...", "chunk_id": 3, "score": 1.0}]},
    {"role": "user", "content": "GPU price?"},
    {"role": "assistant", "content": "The paper does not mention this.", "pages": [],
     "found": False, "passages": []},
]

results = []
pages = ["🏠 Dashboard", "📤 Upload Research Paper", "📑 Paper Analysis",
         "💬 Research Assistant Chat", "ℹ️ About Project"]
for page in pages:
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    app.session_state["agent"] = make_agent()
    app.session_state["chat"] = list(CHAT)
    app.session_state["nav"] = page
    app.run()
    ok = not app.exception
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] render {page}"
          + ("" if ok else f" -> {app.exception[0].message}"))

# Empty session (no paper) must render too.
app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
app.run()
results.append(not app.exception)
print(f"[{'PASS' if not app.exception else 'FAIL'}] render first visit (no paper)")

agent = make_agent()
txt = agent.run("report_txt")
pdf = agent.run("report_pdf")
results.append("RESEARCH METHODOLOGY" in txt and "AI-GENERATED OBSERVATIONS" in txt)
print(f"[{'PASS' if results[-1] else 'FAIL'}] TXT report content")
results.append(pdf[:4] == b"%PDF" and len(pdf) > 2000)
print(f"[{'PASS' if results[-1] else 'FAIL'}] PDF report bytes ({len(pdf)} bytes)")

print(f"\n{sum(results)}/{len(results)} UI checks passed")
sys.exit(0 if all(results) else 1)
