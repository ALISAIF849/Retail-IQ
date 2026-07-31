"""Unit tests for ai.insight_generator.BusinessInsightGenerator.
ai.llm_client.complete is monkeypatched — no real LLM call.
"""

import pandas as pd

import ai.insight_generator as insight_generator
from ai.insight_generator import BusinessInsightGenerator, _format_result


def test_empty_result_short_circuits_without_calling_llm(monkeypatch):
    called = False

    def fake_complete(system, human):
        nonlocal called
        called = True
        return "should not happen"

    monkeypatch.setattr(insight_generator, "complete", fake_complete)

    insight = BusinessInsightGenerator().generate("Any sales?", pd.DataFrame())

    assert "No data" in insight
    assert called is False


def test_generate_returns_llm_output(monkeypatch):
    monkeypatch.setattr(
        insight_generator, "complete", lambda system, human: "Revenue grew 10% month over month."
    )

    df = pd.DataFrame({"revenue": [1000, 1100]})
    insight = BusinessInsightGenerator().generate("How did revenue change?", df)

    assert insight == "Revenue grew 10% month over month."


def test_generate_passes_question_and_data_into_prompt(monkeypatch):
    captured = {}

    def fake_complete(system, human):
        captured["human"] = human
        return "insight"

    monkeypatch.setattr(insight_generator, "complete", fake_complete)

    df = pd.DataFrame({"revenue": [999]})
    BusinessInsightGenerator().generate("What was revenue?", df)

    assert "What was revenue?" in captured["human"]
    assert "999" in captured["human"]


def test_format_result_truncates_large_dataframes():
    df = pd.DataFrame({"n": range(50)})
    text = _format_result(df)

    assert "... and 20 more row(s)" in text
    assert "29" in text  # last row within the truncation limit
    assert "\n30\n" not in text  # first row past the truncation limit is excluded
