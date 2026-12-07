"""
tools/retriever.py - TOOL 3: Context Retriever (deterministic, no AI).

Input : a user question and the paper's text chunks
Output: the most relevant chunks, each with its page number

It uses BM25, a classic keyword-ranking formula used by search engines.
The class exposes one method, retrieve(), so it can later be replaced by a
semantic retriever (Sentence Transformers + FAISS) without changing the agent.
"""

import math
from collections import Counter

from utils.text_processing import tokenize

# Small synonym list so that common research questions find the right text.
# e.g. "What dataset is used?" should also match "corpus" or "benchmark".
QUERY_EXPANSIONS = {
    "dataset": ["data", "corpus", "benchmark", "sample", "collected"],
    "data": ["dataset", "corpus", "benchmark"],
    "methodology": ["method", "approach", "proposed", "framework", "procedure"],
    "method": ["methodology", "approach", "proposed", "framework"],
    "algorithm": ["model", "technique", "network", "classifier", "approach"],
    "technique": ["method", "algorithm", "approach"],
    "result": ["accuracy", "performance", "achieved", "outperform", "table", "score"],
    "finding": ["result", "show", "demonstrate", "observed", "conclude"],
    "limitation": ["limited", "drawback", "weakness", "constraint", "however"],
    "future": ["further", "extend", "extension", "direction", "plan"],
    "objective": ["aim", "goal", "purpose", "propose", "contribution"],
    "aim": ["objective", "goal", "purpose"],
    "problem": ["challenge", "issue", "gap", "motivation"],
    "metric": ["accuracy", "precision", "recall", "f1", "rmse", "evaluation"],
    "evaluation": ["metric", "accuracy", "precision", "recall", "experiment"],
    "experiment": ["experimental", "setup", "evaluation", "trained", "test"],
    "conclusion": ["conclude", "summary", "future"],
    "contribution": ["propose", "novel", "objective"],
}


class KeywordRetriever:
    """BM25 keyword search over text chunks."""

    def __init__(self, chunks: list[dict], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1 = k1
        self.b = b
        # Pre-compute term frequencies for every chunk (done once per paper).
        self.chunk_terms = [Counter(tokenize(c["text"])) for c in chunks]
        self.chunk_lengths = [sum(t.values()) for t in self.chunk_terms]
        self.avg_length = (sum(self.chunk_lengths) / len(chunks)) if chunks else 0
        # Document frequency: in how many chunks does each word appear?
        self.doc_freq = Counter()
        for terms in self.chunk_terms:
            self.doc_freq.update(terms.keys())

    def _expand_query(self, question: str) -> dict[str, float]:
        """Question words get weight 1.0; synonyms get a lower weight 0.4."""
        weights = {}
        for token in tokenize(question):
            weights[token] = 1.0
        for token in list(weights):
            for synonym in QUERY_EXPANSIONS.get(token, []):
                weights.setdefault(synonym, 0.4)
        return weights

    def _idf(self, term: str) -> float:
        n = len(self.chunks)
        df = self.doc_freq.get(term, 0)
        return math.log(1 + (n - df + 0.5) / (df + 0.5))

    def retrieve(self, question: str, top_k: int = 5) -> list[dict]:
        """Return up to top_k chunks sorted by relevance (score > 0 only)."""
        if not self.chunks:
            return []
        query = self._expand_query(question)
        if not query:
            return []

        scored = []
        for index, terms in enumerate(self.chunk_terms):
            score = 0.0
            length_norm = 1 - self.b + self.b * (self.chunk_lengths[index] / (self.avg_length or 1))
            for term, weight in query.items():
                freq = terms.get(term, 0)
                if freq == 0:
                    continue
                tf = (freq * (self.k1 + 1)) / (freq + self.k1 * length_norm)
                score += weight * self._idf(term) * tf
            if score > 0:
                scored.append((score, index))

        scored.sort(reverse=True)
        results = []
        for score, index in scored[:top_k]:
            chunk = dict(self.chunks[index])
            chunk["score"] = round(score, 3)
            results.append(chunk)
        # Present passages in reading order (by page), which helps the LLM.
        results.sort(key=lambda c: (c["page"], c["chunk_id"]))
        return results

    def first_chunks(self, count: int = 3) -> list[dict]:
        """Fallback context: the opening of the paper (title + abstract)."""
        return [dict(c, score=0.0) for c in self.chunks[:count]]
