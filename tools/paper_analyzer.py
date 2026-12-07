"""
tools/paper_analyzer.py - TOOL 2: Research Paper Analyzer (uses the LLM).

Input : extracted pages of the paper
Output: a structured analysis (objective, methodology, dataset, results, ...)

We ask Gemini to answer in JSON that follows a fixed schema (defined below with
Pydantic). This "structured output" makes the result reliable to display in the
dashboard and in reports.
"""

from pydantic import BaseModel, Field

import config
from agent.prompts import ANALYSIS_PROMPT, NOT_SPECIFIED, TRUNCATION_NOTE
from utils.text_processing import build_paper_context


class SectionInfo(BaseModel):
    content: str = Field(description="Summary text, or 'Not specified in the paper'.")
    pages: list[int] = Field(description="Supporting page numbers.")


class AlgorithmItem(BaseModel):
    name: str
    role: str
    page: int


class ResultItem(BaseModel):
    metric: str
    value: str
    context: str
    page: int


class PaperAnalysis(BaseModel):
    title: str
    abstract: SectionInfo
    research_problem: SectionInfo
    objectives: SectionInfo
    research_questions: SectionInfo
    methodology: SectionInfo
    algorithms_techniques: SectionInfo
    dataset: SectionInfo
    experimental_setup: SectionInfo
    evaluation_metrics: SectionInfo
    important_results: SectionInfo
    main_findings: SectionInfo
    author_limitations: SectionInfo
    ai_observations: str
    future_directions: SectionInfo
    conclusion: SectionInfo
    algorithms_table: list[AlgorithmItem]
    results_table: list[ResultItem]
    keywords: list[str]
    simple_summary: str


# Display order and labels for the 15 summary sections (used by UI and reports).
SECTION_LABELS = [
    ("abstract", "Abstract"),
    ("research_problem", "Research Problem"),
    ("objectives", "Research Objectives"),
    ("research_questions", "Research Questions"),
    ("methodology", "Research Methodology"),
    ("algorithms_techniques", "Algorithms and Techniques"),
    ("dataset", "Dataset Used"),
    ("experimental_setup", "Experimental Setup"),
    ("evaluation_metrics", "Evaluation Metrics"),
    ("important_results", "Important Results"),
    ("main_findings", "Main Findings"),
    ("author_limitations", "Limitations (stated by the authors)"),
    ("future_directions", "Future Research Directions"),
    ("conclusion", "Conclusion"),
]


def build_analysis_prompt(pages: list[dict]) -> tuple[str, bool]:
    """Create the analysis prompt from the paper's pages."""
    paper_text, truncated = build_paper_context(pages, config.MAX_ANALYSIS_CHARS)
    prompt = ANALYSIS_PROMPT.format(
        not_specified=NOT_SPECIFIED,
        truncation_note=TRUNCATION_NOTE if truncated else "",
        paper_text=paper_text,
    )
    return prompt, truncated


def clean_analysis(analysis: dict, total_pages: int) -> dict:
    """Remove impossible page numbers the model might produce (safety check)."""
    valid = set(range(1, total_pages + 1))
    for key, _label in SECTION_LABELS:
        section = analysis.get(key) or {}
        section["pages"] = sorted({p for p in section.get("pages", []) if p in valid})
        if not section.get("content", "").strip():
            section["content"] = NOT_SPECIFIED
        if section["content"].strip().rstrip(".") == NOT_SPECIFIED:
            section["pages"] = []
        analysis[key] = section
    for row in analysis.get("algorithms_table", []) + analysis.get("results_table", []):
        if row.get("page") not in valid:
            row["page"] = None
    if not analysis.get("title", "").strip():
        analysis["title"] = "Untitled paper"
    return analysis
