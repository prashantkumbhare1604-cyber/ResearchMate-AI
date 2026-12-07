"""
tests/test_core.py - Automated checks for ResearchMate AI.

Run from the project folder:
    python tests/make_test_files.py     (once, creates the test PDFs)
    python tests/test_core.py

Part A runs without internet or API key (deterministic tools).
Part B runs only when GEMINI_API_KEY is configured (live Gemini calls).
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import config  # noqa: E402
from agent.research_agent import AIServiceError, ResearchAgent  # noqa: E402
from tools.pdf_extractor import PDFProcessingError, extract_pdf  # noqa: E402

DATA = ROOT / "tests" / "data"
SAMPLE = ROOT / "assets" / "sample_paper.pdf"
NLP = DATA / "paper_nlp.pdf"

results = []


def check(name, condition, detail=""):
    results.append(bool(condition))
    print(f"[{'PASS' if condition else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))


def expect_pdf_error(name, file_name, data, must_contain):
    try:
        extract_pdf(file_name, data)
        check(name, False, "no error raised")
    except PDFProcessingError as error:
        check(name, must_contain.lower() in str(error).lower(), str(error)[:80])


# ---------------------------------------------------------------- Part A
print("=== Part A: offline tests ===")

doc = extract_pdf(SAMPLE.name, SAMPLE.read_bytes())
check("Sample paper extracts", doc["extracted_pages"] == doc["total_pages"] == 3,
      f"{doc['extracted_pages']}/{doc['total_pages']} pages")
check("Page numbers preserved", [p["page_number"] for p in doc["pages"]] == [1, 2, 3])
check("Page 2 holds the Methodology", "Methodology" in doc["pages"][1]["text"])
check("Page 3 holds the Results table", "94.2" in doc["pages"][2]["text"])

nlp_doc = extract_pdf(NLP.name, NLP.read_bytes())
check("Second paper extracts", nlp_doc["total_pages"] == 2)

expect_pdf_error("Wrong extension rejected", "paper.docx", b"%PDF-1.4", "unsupported")
expect_pdf_error("Empty file rejected", "empty.pdf", b"", "empty")
expect_pdf_error("Renamed text file rejected", "x.pdf", (DATA / "not_a_pdf.pdf").read_bytes(), "valid pdf")
expect_pdf_error("Corrupted PDF rejected", "c.pdf", (DATA / "corrupted.pdf").read_bytes(), "")
expect_pdf_error("Scanned PDF explained", "s.pdf", (DATA / "scanned.pdf").read_bytes(), "OCR")
expect_pdf_error("Oversized file rejected", "big.pdf",
                 b"%PDF-1.4" + b"0" * (config.MAX_FILE_SIZE_BYTES + 1), "maximum")

agent = ResearchAgent(api_key=None)
agent.run("load_pdf", file_name=SAMPLE.name, file_bytes=SAMPLE.read_bytes())
hits = agent.retriever.retrieve("What dataset is used?", top_k=3)
check("Retriever finds dataset passage", any("LeafScan-5K dataset" in h["text"] for h in hits),
      f"pages {[h['page'] for h in hits]}")
hits = agent.retriever.retrieve("What are the limitations?", top_k=3)
check("Retriever finds limitations", any("limitations" in h["text"].lower() and h["page"] == 3 for h in hits))
check("Retriever returns nothing for unrelated words",
      agent.retriever.retrieve("zzqx blorf", top_k=3) == [])

try:
    agent.run("analyze")
    check("Missing API key handled", False)
except AIServiceError as error:
    check("Missing API key handled", "missing" in str(error).lower())
try:
    agent.run("ask", question="   ")
    check("Empty question rejected", False)
except ValueError:
    check("Empty question rejected", True)

bad_agent = ResearchAgent(api_key="invalid-key-for-testing")
bad_agent.run("load_pdf", file_name=SAMPLE.name, file_bytes=SAMPLE.read_bytes())
try:
    bad_agent.run("ask", question="What is the objective?")
    check("Invalid API key handled", False)
except AIServiceError as error:
    message = str(error)
    check("Invalid API key handled", "invalid" in message.lower() or "connect" in message.lower(),
          message)
    check("Key never shown in error", "invalid-key-for-testing" not in message)

# ---------------------------------------------------------------- Part B
api_key = config.get_api_key()
if not api_key:
    print("\n=== Part B skipped: GEMINI_API_KEY not configured ===")
else:
    print(f"\n=== Part B: live Gemini tests (model {config.get_model_name()}) ===")
    for paper in (SAMPLE, NLP):
        live = ResearchAgent(api_key)
        live.run("load_pdf", file_name=paper.name, file_bytes=paper.read_bytes())
        analysis = live.run("analyze")
        print(f"\n--- {paper.name} -> {analysis['title']}")
        print("Objective :", analysis["objectives"]["content"][:200], analysis["objectives"]["pages"])
        print("Method    :", analysis["methodology"]["content"][:200], analysis["methodology"]["pages"])
        print("Future    :", analysis["future_directions"]["content"][:200])
        check(f"[{paper.name}] summary generated", len(analysis["simple_summary"]) > 40)
        check(f"[{paper.name}] objectives extracted", "not specified" not in analysis["objectives"]["content"].lower())
        check(f"[{paper.name}] methodology identified", "not specified" not in analysis["methodology"]["content"].lower())
        check(f"[{paper.name}] page references present", bool(analysis["methodology"]["pages"]))
        check(f"[{paper.name}] TXT report", "RESEARCH METHODOLOGY" in live.run("report_txt"))
        check(f"[{paper.name}] PDF report", live.run("report_pdf")[:4] == b"%PDF")

        answer = live.run("ask", question="What dataset is used?", history=[])
        print("Q: What dataset is used? ->", answer["answer"][:200], answer["pages"])
        check(f"[{paper.name}] Q&A answers with pages", answer["found_in_paper"] and answer["pages"])

        unsupported = live.run("ask", question="What was the GPU price in Indian rupees?", history=[])
        print("Q: unsupported ->", unsupported["answer"][:200])
        check(f"[{paper.name}] unsupported question handled", not unsupported["found_in_paper"])

    # The NLP paper has no future-work section -> must be "Not specified".
    print("\nNLP paper future directions:", analysis["future_directions"]["content"][:150])

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
