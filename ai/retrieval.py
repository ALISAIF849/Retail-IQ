"""Retrieval-augmented few-shot examples for NL-to-SQL: retrieves the most
relevant of Sprint 4's 57 curated business queries for a given question,
so the LLM sees real, already-correct RetailIQ SQL patterns instead of
generating from the schema alone.

Why TF-IDF + FAISS instead of an embeddings API: pulling in a dedicated
embeddings provider just for retrieval would add a second account/dependency
to keep in sync with whichever chat-completion provider is configured (see
ai/llm_client.py's own provider-swap history). TF-IDF over a 57-document
corpus is small enough that a classical bag-of-words vectorizer
retrieves well, is instant to build (no network call, no cost), and keeps
FAISS doing the one thing it's for — fast nearest-neighbor search over dense
vectors — with TruncatedSVD supplying the dense vectors TF-IDF alone
doesn't produce.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import faiss
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from configs.settings import REPO_ROOT

logger = logging.getLogger(__name__)

QUERIES_DIR = REPO_ROOT / "analytics" / "sql" / "queries"
_QUERY_MARKER = re.compile(r"(?=-- Q\d+:)")
_DESCRIPTION_PATTERN = re.compile(r"-- Q\d+:\s*(.+)")

# SVD component count: bounded by corpus size (TruncatedSVD requires
# n_components < n_samples), and 32 is already generous for ~57 short
# documents — this isn't trying to capture fine-grained topic structure,
# just enough signal to rank "similar" above "unrelated."
_SVD_COMPONENTS = 32


@dataclass(frozen=True)
class QueryExample:
    """One retrievable business query: its plain-English description and
    the SQL that answers it."""

    description: str
    sql: str
    source_file: str


def _load_corpus(queries_dir: Path = QUERIES_DIR) -> list[QueryExample]:
    examples: list[QueryExample] = []
    for sql_file in sorted(queries_dir.glob("*.sql")):
        text = sql_file.read_text(encoding="utf-8")
        chunks = _QUERY_MARKER.split(text)
        for chunk in chunks:
            chunk = chunk.strip()
            match = _DESCRIPTION_PATTERN.match(chunk)
            if not match:
                continue  # preamble before the first "-- Qn:" marker
            description = match.group(1).strip()
            sql = chunk[match.end() :].strip()
            if sql:
                examples.append(
                    QueryExample(description=description, sql=sql, source_file=sql_file.name)
                )
    logger.info("Loaded %d canned business queries from %s", len(examples), queries_dir)
    return examples


class QueryRetriever:
    """Builds an in-memory FAISS index over the canned business queries and
    retrieves the most relevant ones for a natural-language question.

    Rebuilt on every process start rather than persisted — the corpus is
    small (57 documents) and static within a run, so an on-disk index would
    add staleness risk for no measurable startup-time benefit.
    """

    def __init__(self, queries_dir: Path = QUERIES_DIR):
        self._examples = _load_corpus(queries_dir)
        if not self._examples:
            self._vectorizer = None
            self._svd = None
            self._index = None
            return

        descriptions = [ex.description for ex in self._examples]
        self._vectorizer = TfidfVectorizer(stop_words="english")
        tfidf_matrix = self._vectorizer.fit_transform(descriptions)

        n_components = min(_SVD_COMPONENTS, tfidf_matrix.shape[1] - 1, len(self._examples) - 1)
        n_components = max(n_components, 1)
        self._svd = TruncatedSVD(n_components=n_components, random_state=42)
        dense_vectors = self._svd.fit_transform(tfidf_matrix).astype("float32")

        self._index = faiss.IndexFlatL2(dense_vectors.shape[1])
        self._index.add(dense_vectors)

    def retrieve(self, question: str, k: int = 3) -> list[QueryExample]:
        """Return up to `k` examples most similar to `question`."""
        if not self._examples or self._index is None:
            return []

        query_vector = self._svd.transform(self._vectorizer.transform([question])).astype("float32")
        k = min(k, len(self._examples))
        _distances, indices = self._index.search(query_vector, k)
        return [self._examples[i] for i in indices[0] if i != -1]
