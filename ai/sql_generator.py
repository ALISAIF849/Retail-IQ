"""Natural-language-to-SQL: turns a plain-English business question into a
validated, read-only SQL statement and (optionally) runs it against the
warehouse.

The three-step pipeline is deliberate and never short-circuited: retrieve
similar known-good examples -> generate SQL grounded in the real schema ->
validate before execution. Skipping the validation step for "trusted" input
isn't an option this module exposes at all — see ai/sql_guard.py.
"""

from __future__ import annotations

import logging
import re

import pandas as pd
from sqlalchemy.engine import Engine

from ai.llm_client import complete
from ai.memory import ConversationMemory
from ai.prompts import SQL_GENERATION_PROMPT, render
from ai.retrieval import QueryExample, QueryRetriever
from ai.schema_context import get_schema_description
from ai.sql_guard import validate_read_only_sql

logger = logging.getLogger(__name__)

_CODE_FENCE_PATTERN = re.compile(r"^```(?:sql)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)


class NaturalLanguageToSQL:
    """Generates SQL for a natural-language question against the RetailIQ
    warehouse, optionally executing it.
    """

    def __init__(self, engine: Engine, retriever: QueryRetriever | None = None):
        self.engine = engine
        self.retriever = retriever or QueryRetriever()

    def generate(self, question: str, *, memory: ConversationMemory | None = None) -> str:
        """Return a validated, read-only SQL statement for `question`."""
        schema = get_schema_description(self.engine)
        examples = self.retriever.retrieve(question)
        system, human = render(
            SQL_GENERATION_PROMPT,
            schema=schema,
            examples=_format_examples(examples),
            question=question,
        )
        if memory is not None and memory.as_transcript():
            human = f"Conversation so far:\n{memory.as_transcript()}\n\n" f"New question: {human}"

        raw_sql = complete(system, human)
        sql = validate_read_only_sql(_strip_code_fences(raw_sql))
        logger.info("Generated SQL for question %r: %s", question, sql)
        return sql

    def generate_and_execute(
        self, question: str, *, memory: ConversationMemory | None = None
    ) -> tuple[str, pd.DataFrame]:
        """Generate SQL for `question`, run it, and return (sql, result)."""
        sql = self.generate(question, memory=memory)
        df = pd.read_sql(sql, self.engine)
        logger.info("Executed generated SQL, returned %d row(s)", len(df))
        return sql, df


def _strip_code_fences(text: str) -> str:
    """Defensive cleanup: the prompt instructs the model not to wrap SQL in
    markdown fences, but models don't always follow formatting instructions
    perfectly — strip them if present rather than failing validation on
    something that's otherwise valid SQL.
    """
    return _CODE_FENCE_PATTERN.sub("", text).strip()


def _format_examples(examples: list[QueryExample]) -> str:
    if not examples:
        return "(no similar examples found)"
    return "\n\n".join(f"-- {ex.description}\n{ex.sql}" for ex in examples)
