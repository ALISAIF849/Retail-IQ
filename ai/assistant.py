"""Top-level entry point for Sprint 8: ties NL-to-SQL, insight generation,
and conversation memory into a single ``ask()`` call.

This is the object a future API router (or the CLI in ai/cli.py) talks to —
it deliberately doesn't know about HTTP, argparse, or any particular
front-end, the same separation of concerns api/services/*.py keeps from
api/routers/*.py.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd
from sqlalchemy.engine import Engine

from ai.insight_generator import BusinessInsightGenerator
from ai.memory import ConversationMemory
from ai.sql_generator import NaturalLanguageToSQL

logger = logging.getLogger(__name__)


@dataclass
class AssistantAnswer:
    """Everything one `ask()` call produces — the SQL and raw result are
    kept alongside the insight, not just the final text, so a caller (a
    future API endpoint, a notebook, a test) can inspect or re-use any part
    of the pipeline's output.
    """

    question: str
    sql: str
    result: pd.DataFrame
    insight: str


class RetailIQAssistant:
    """A conversational assistant over the RetailIQ warehouse.

    Each ``ask()`` call generates SQL grounded in the real schema, executes
    it (read-only, guarded — see ai/sql_guard.py), and turns the result into
    a plain-English insight, while remembering prior turns so follow-up
    questions ("what about last quarter?") have context to resolve against.
    """

    def __init__(self, engine: Engine, *, memory: ConversationMemory | None = None):
        self.engine = engine
        self.sql_generator = NaturalLanguageToSQL(engine)
        self.insight_generator = BusinessInsightGenerator()
        self.memory = memory or ConversationMemory()

    def ask(self, question: str) -> AssistantAnswer:
        sql, result = self.sql_generator.generate_and_execute(question, memory=self.memory)
        insight = self.insight_generator.generate(question, result)

        self.memory.add_user_message(question)
        self.memory.add_ai_message(insight)

        logger.info("Answered question %r (%d row(s))", question, len(result))
        return AssistantAnswer(question=question, sql=sql, result=result, insight=insight)
