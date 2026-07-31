"""Unit tests for ai.report_generator.ReportGenerator. The NL-to-SQL and
insight pipeline steps are monkeypatched — no LLM, no database.
"""

import pandas as pd
import pytest

import ai.report_generator as report_generator
from ai.exceptions import AIError, UnsafeSQLError
from ai.insight_generator import BusinessInsightGenerator
from ai.report_generator import ReportGenerator
from ai.sql_generator import NaturalLanguageToSQL


@pytest.fixture(autouse=True)
def _fake_pipeline(monkeypatch):
    def fake_generate_and_execute(self, question, memory=None):
        return f"SELECT '{question}'", pd.DataFrame({"value": [1]})

    def fake_generate_insight(self, question, result):
        return f"Insight for: {question}"

    def fake_complete(system, human):
        return "Narrative sentence."

    monkeypatch.setattr(NaturalLanguageToSQL, "generate_and_execute", fake_generate_and_execute)
    monkeypatch.setattr(BusinessInsightGenerator, "generate", fake_generate_insight)
    monkeypatch.setattr(report_generator, "complete", fake_complete)


def test_build_section_wires_sql_result_insight_and_narrative():
    section = ReportGenerator(engine=object()).build_section("What is total revenue?")

    assert section.sql == "SELECT 'What is total revenue?'"
    assert section.insight == "Insight for: What is total revenue?"
    assert section.narrative == "Narrative sentence."
    assert list(section.result["value"]) == [1]


def test_generate_report_renders_all_sections_as_markdown():
    questions = ["Question one?", "Question two?"]
    markdown = ReportGenerator(engine=object()).generate_report(questions, title="Test Report")

    assert "# Test Report" in markdown
    assert "## Question one?" in markdown
    assert "## Question two?" in markdown
    assert "Insight for: Question one?" in markdown
    assert "```sql" in markdown


def test_generate_report_skips_failing_sections(monkeypatch):
    def flaky_generate_and_execute(self, question, memory=None):
        if question == "bad question":
            raise UnsafeSQLError("nope")
        return f"SELECT '{question}'", pd.DataFrame({"value": [1]})

    monkeypatch.setattr(NaturalLanguageToSQL, "generate_and_execute", flaky_generate_and_execute)

    markdown = ReportGenerator(engine=object()).generate_report(["good question", "bad question"])

    assert "## good question" in markdown
    assert "## bad question" not in markdown


def test_generate_report_raises_when_every_section_fails(monkeypatch):
    def always_fails(self, question, memory=None):
        raise UnsafeSQLError("nope")

    monkeypatch.setattr(NaturalLanguageToSQL, "generate_and_execute", always_fails)

    with pytest.raises(AIError):
        ReportGenerator(engine=object()).generate_report(["only question"])


def test_generate_and_save_writes_markdown_file(monkeypatch, tmp_path):
    monkeypatch.setattr(report_generator, "REPORTS_DIR", tmp_path)

    path = ReportGenerator(engine=object()).generate_and_save(["Only question?"])

    assert path.parent == tmp_path
    assert path.exists()
    assert "Only question?" in path.read_text(encoding="utf-8")
