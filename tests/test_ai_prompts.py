"""Unit tests for ai.prompts — LangChain ChatPromptTemplate rendering.
No LLM, no database.
"""

from ai.prompts import (
    INSIGHT_GENERATION_PROMPT,
    REPORT_NARRATIVE_PROMPT,
    SQL_GENERATION_PROMPT,
    render,
)


def test_render_splits_system_and_human_text():
    system, human = render(
        SQL_GENERATION_PROMPT,
        schema="Schema: retailiq\n  - dim_product",
        examples="(none)",
        question="How many products do we have?",
    )
    assert "dim_product" in system
    assert "SELECT" in system  # instructions live in the system message
    assert human == "How many products do we have?"


def test_render_insight_prompt_includes_question_and_result():
    system, human = render(
        INSIGHT_GENERATION_PROMPT,
        question="What were total sales?",
        result="total_sales\n1000\n",
    )
    assert "business analyst" in system.lower()
    assert "What were total sales?" in human
    assert "1000" in human


def test_render_report_narrative_prompt():
    system, human = render(
        REPORT_NARRATIVE_PROMPT,
        question="Which products sell best?",
        insight="Widget A drives 40% of revenue.",
    )
    assert "narrative" in system.lower()
    assert "Widget A drives 40% of revenue." in human
