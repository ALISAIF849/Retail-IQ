"""Unit tests for ai.assistant.RetailIQAssistant. NL-to-SQL and insight
generation are monkeypatched — no LLM, no database.
"""

import pandas as pd
import pytest

from ai.assistant import RetailIQAssistant
from ai.insight_generator import BusinessInsightGenerator
from ai.sql_generator import NaturalLanguageToSQL


@pytest.fixture(autouse=True)
def _fake_pipeline(monkeypatch):
    def fake_generate_and_execute(self, question, memory=None):
        return f"SELECT '{question}'", pd.DataFrame({"value": [1]})

    def fake_generate_insight(self, question, result):
        return f"Insight for: {question}"

    monkeypatch.setattr(NaturalLanguageToSQL, "generate_and_execute", fake_generate_and_execute)
    monkeypatch.setattr(BusinessInsightGenerator, "generate", fake_generate_insight)


def test_ask_returns_full_answer():
    assistant = RetailIQAssistant(engine=object())

    answer = assistant.ask("What is total revenue?")

    assert answer.question == "What is total revenue?"
    assert answer.sql == "SELECT 'What is total revenue?'"
    assert answer.insight == "Insight for: What is total revenue?"
    assert list(answer.result["value"]) == [1]


def test_ask_updates_conversation_memory():
    assistant = RetailIQAssistant(engine=object())

    assistant.ask("What is total revenue?")

    transcript = assistant.memory.as_transcript()
    assert "User: What is total revenue?" in transcript
    assert "Assistant: Insight for: What is total revenue?" in transcript


def test_second_ask_sees_prior_turn_via_memory(monkeypatch):
    captured_memories = []

    def fake_generate_and_execute(self, question, memory=None):
        captured_memories.append(memory.as_transcript() if memory else "")
        return f"SELECT '{question}'", pd.DataFrame({"value": [1]})

    monkeypatch.setattr(NaturalLanguageToSQL, "generate_and_execute", fake_generate_and_execute)

    assistant = RetailIQAssistant(engine=object())
    assistant.ask("first question")
    assistant.ask("second question")

    assert captured_memories[0] == ""
    assert "first question" in captured_memories[1]
