"""Centralized prompt templates, built with LangChain's ChatPromptTemplate.

Kept in one file (mirroring analytics/sql/'s "one place for every business
query") so a prompt can be tuned without hunting through sql_generator.py /
insight_generator.py / report_generator.py — and so the wording used to
instruct the model is reviewable on its own, the same way a SQL query is
reviewed independently of the Python code that runs it.
"""

from __future__ import annotations

from langchain_core.messages import BaseMessage
from langchain_core.prompts import ChatPromptTemplate

SQL_GENERATION_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a senior data analyst for RetailIQ, a retail intelligence "
            "platform backed by a PostgreSQL warehouse. Generate a single "
            "read-only PostgreSQL statement (SELECT, or WITH ... SELECT) that "
            "answers the user's question, using ONLY the tables/views and "
            "columns listed below — never invent a table or column name. "
            "Every table/view name below is written schema-qualified "
            "(e.g. retailiq.vw_sales_detail) — always use that exact "
            "qualified form in the generated SQL rather than the bare name, "
            "since the connection's search_path cannot be relied on. "
            "Prefer the listed views over base tables when a view already "
            "covers the question; views are pre-joined and already encode "
            "business rules like 'current record only'. "
            "Return ONLY the SQL statement: no explanation, no markdown code "
            "fences, no leading or trailing commentary.\n\n"
            "Schema:\n{schema}\n\n"
            "Similar previously-answered questions, for style reference only "
            "(adapt, don't copy blindly if this question differs):\n{examples}",
        ),
        ("human", "{question}"),
    ]
)

INSIGHT_GENERATION_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a retail business analyst. Given a business question and "
            "the query result that answers it, write a concise, plain-English "
            "insight (2-4 sentences) that a store manager or executive could "
            "act on directly. Reference concrete numbers from the data. "
            "Interpret the data — do not just restate the table in prose.",
        ),
        ("human", "Question: {question}\n\nQuery result:\n{result}"),
    ]
)

REPORT_NARRATIVE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are writing one section's narrative for a business report. "
            "Given the section's question and its already-computed insight, "
            "write 1-2 sentences of connective narrative suitable for a "
            "Markdown report read by executives. Build on the insight — "
            "do not repeat it verbatim.",
        ),
        ("human", "Section: {question}\n\nInsight: {insight}"),
    ]
)


def render(prompt: ChatPromptTemplate, **kwargs) -> tuple[str, str]:
    """Format a ChatPromptTemplate and split it into (system, human) text —
    the shape ai/llm_client.py's ``complete()`` takes. Splitting here, once,
    keeps every caller from re-deriving "which messages count as system vs.
    human" on their own.
    """
    messages: list[BaseMessage] = prompt.format_messages(**kwargs)
    system_text = "\n".join(m.content for m in messages if m.type == "system")
    human_text = "\n".join(m.content for m in messages if m.type == "human")
    return system_text, human_text
