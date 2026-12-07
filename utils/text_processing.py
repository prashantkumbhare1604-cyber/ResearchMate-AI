"""
utils/text_processing.py - Small, deterministic text helpers (no AI here).

* clean_text()      -> tidy whitespace extracted from a PDF page
* chunk_pages()     -> split pages into overlapping chunks that remember their page
* tokenize()        -> turn text into lowercase keywords (stop-words removed)
* build_paper_context() -> join pages with [Page N] markers for the LLM
"""

import re

# Common English words that carry little meaning for search.
STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "of", "at", "by", "for", "with",
    "about", "against", "between", "into", "through", "during", "before", "after",
    "above", "below", "to", "from", "up", "down", "in", "out", "on", "off", "over",
    "under", "again", "further", "then", "once", "here", "there", "when", "where",
    "why", "how", "all", "any", "both", "each", "few", "more", "most", "other",
    "some", "such", "no", "nor", "not", "only", "own", "same", "so", "than", "too",
    "very", "can", "will", "just", "should", "now", "is", "are", "was", "were", "be",
    "been", "being", "have", "has", "had", "having", "do", "does", "did", "doing",
    "i", "me", "my", "we", "our", "you", "your", "he", "she", "it", "its", "they",
    "them", "their", "what", "which", "who", "whom", "this", "that", "these",
    "those", "am", "would", "could", "also", "et", "al", "paper", "please", "tell",
    "explain", "describe", "give", "show", "used", "use", "using",
}


def clean_text(text: str) -> str:
    """Remove noise that PDF extraction typically produces."""
    if not text:
        return ""
    text = text.replace("\x00", " ")
    # Re-join words hyphenated across line breaks: "classi-\nfication" -> "classification"
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # Collapse runs of spaces/tabs, then collapse 3+ newlines to a paragraph break.
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def tokenize(text: str) -> list[str]:
    """Lowercase words of 2+ characters, without stop-words.

    Very simple stemming: a trailing plural "s" is removed so that
    "algorithms" matches "algorithm".
    """
    words = re.findall(r"[a-z0-9][a-z0-9\-]+", text.lower())
    tokens = []
    for word in words:
        if word in STOPWORDS:
            continue
        if len(word) > 4 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        tokens.append(word)
    return tokens


def chunk_pages(pages: list[dict], chunk_size: int, overlap: int) -> list[dict]:
    """Split each page's text into overlapping chunks.

    Every chunk keeps its page number, which is how answers can cite pages.
    Chunks never cross page boundaries, so the page reference is always exact.
    """
    chunks = []
    for page in pages:
        text = page["text"]
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            # Try to end the chunk at a sentence or line boundary.
            if end < len(text):
                boundary = max(text.rfind(". ", start, end), text.rfind("\n", start, end))
                if boundary > start + chunk_size // 2:
                    end = boundary + 1
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    {"chunk_id": len(chunks), "page": page["page_number"], "text": piece}
                )
            if end >= len(text):
                break
            start = max(end - overlap, start + 1)
    return chunks


def build_paper_context(pages: list[dict], max_chars: int) -> tuple[str, bool]:
    """Join page texts with [Page N] markers so the LLM can cite pages.

    If the paper is longer than max_chars, we keep the beginning (title,
    abstract, method) and the end (results, conclusion) and drop the middle.
    Returns (context_text, was_truncated).
    """
    blocks = [f"[Page {p['page_number']}]\n{p['text']}" for p in pages if p["text"]]
    full = "\n\n".join(blocks)
    if len(full) <= max_chars:
        return full, False

    head_budget = int(max_chars * 0.7)
    tail_budget = max_chars - head_budget
    head, tail = [], []
    used = 0
    for block in blocks:  # take pages from the start
        if used + len(block) > head_budget:
            break
        head.append(block)
        used += len(block)
    used = 0
    for block in reversed(blocks[len(head):]):  # take pages from the end
        if used + len(block) > tail_budget:
            break
        tail.insert(0, block)
        used += len(block)
    # If even a single page is huge, fall back to a plain cut.
    if not head and not tail:
        return full[:max_chars], True
    note = "\n\n[... middle pages omitted because the paper is very long ...]\n\n"
    return "\n\n".join(head) + note + "\n\n".join(tail), True
