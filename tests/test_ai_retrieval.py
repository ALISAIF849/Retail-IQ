"""Unit tests for ai.retrieval.QueryRetriever — loads the real 57 canned
business queries from analytics/sql/queries/ and retrieves by similarity.
No LLM, no database: this is pure text processing over files already in
the repo.
"""

from ai.retrieval import QueryRetriever, _load_corpus


def test_load_corpus_finds_all_canned_queries():
    examples = _load_corpus()
    # Sprint 4 documents 57 curated queries (Q1-Q57) across 9 files.
    assert len(examples) == 57
    assert all(ex.description and ex.sql for ex in examples)


def test_retriever_returns_requested_number_of_examples():
    retriever = QueryRetriever()
    results = retriever.retrieve("What are the top products by revenue?", k=3)
    assert 0 < len(results) <= 3


def test_retriever_finds_relevant_example_for_a_product_revenue_question():
    retriever = QueryRetriever()
    results = retriever.retrieve("Which products bring in the most revenue?", k=5)
    combined = " ".join(ex.description.lower() for ex in results)
    assert "product" in combined or "revenue" in combined


def test_retriever_caps_k_at_corpus_size():
    retriever = QueryRetriever()
    results = retriever.retrieve("anything", k=10_000)
    assert len(results) == len(retriever._examples)


def test_retriever_on_empty_corpus_returns_nothing(tmp_path):
    retriever = QueryRetriever(queries_dir=tmp_path)
    assert retriever.retrieve("anything", k=3) == []
