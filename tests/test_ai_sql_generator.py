"""Unit tests for ai.sql_generator.NaturalLanguageToSQL.

The LLM call (ai.llm_client.complete) and schema introspection
(ai.schema_context.get_schema_description) are monkeypatched — this tests
the generator's own logic (prompting, code-fence cleanup, validation,
memory inclusion), not the database or the model itself.
"""

import pandas as pd
import pytest

import ai.sql_generator as sql_generator
from ai.exceptions import UnsafeSQLError
from ai.memory import ConversationMemory
from ai.sql_generator import NaturalLanguageToSQL


class _FakeRetriever:
    def __init__(self, examples=None):
        self._examples = examples or []

    def retrieve(self, question, k=3):
        return self._examples


@pytest.fixture(autouse=True)
def _fake_schema(monkeypatch):
    monkeypatch.setattr(
        sql_generator, "get_schema_description", lambda engine: "Schema: retailiq\n  - dim_product"
    )


def _generator(retriever=None):
    return NaturalLanguageToSQL(engine=object(), retriever=retriever or _FakeRetriever())


def test_generate_returns_validated_sql(monkeypatch):
    monkeypatch.setattr(sql_generator, "complete", lambda system, human: "SELECT 1")

    sql = _generator().generate("How many products do we have?")

    assert sql == "SELECT 1"


def test_generate_strips_markdown_code_fences(monkeypatch):
    monkeypatch.setattr(sql_generator, "complete", lambda system, human: "```sql\nSELECT 1\n```")

    sql = _generator().generate("How many products do we have?")

    assert sql == "SELECT 1"


def test_generate_raises_when_llm_produces_unsafe_sql(monkeypatch):
    monkeypatch.setattr(
        sql_generator, "complete", lambda system, human: "DROP TABLE retailiq.dim_product"
    )

    with pytest.raises(UnsafeSQLError):
        _generator().generate("delete everything")


def test_generate_includes_conversation_history_in_prompt(monkeypatch):
    captured = {}

    def fake_complete(system, human):
        captured["human"] = human
        return "SELECT 1"

    monkeypatch.setattr(sql_generator, "complete", fake_complete)

    memory = ConversationMemory()
    memory.add_user_message("What were total sales last month?")
    memory.add_ai_message("Total sales were $1,000.")

    _generator().generate("What about the month before that?", memory=memory)

    assert "Conversation so far:" in captured["human"]
    assert "What were total sales last month?" in captured["human"]


def test_generate_and_execute_returns_sql_and_dataframe(monkeypatch):
    monkeypatch.setattr(sql_generator, "complete", lambda system, human: "SELECT 1 AS n")
    fake_df = pd.DataFrame({"n": [1]})
    monkeypatch.setattr(sql_generator.pd, "read_sql", lambda sql, engine: fake_df)

    sql, df = _generator().generate_and_execute("How many products?")

    assert sql == "SELECT 1 AS n"
    assert df.equals(fake_df)


def test_generate_passes_retrieved_examples_into_prompt(monkeypatch):
    from ai.retrieval import QueryExample

    captured = {}

    def fake_complete(system, human):
        captured["system"] = system
        return "SELECT 1"

    monkeypatch.setattr(sql_generator, "complete", fake_complete)
    retriever = _FakeRetriever(
        examples=[
            QueryExample(description="Top products by revenue", sql="SELECT 1", source_file="x.sql")
        ]
    )

    _generator(retriever=retriever).generate("Which products sell best?")

    assert "Top products by revenue" in captured["system"]
