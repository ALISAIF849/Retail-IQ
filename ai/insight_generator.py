"""Business insight generation: turns a query result into a plain-English
takeaway a non-technical stakeholder can act on.

Deliberately separate from ai/sql_generator.py — generating correct SQL and
interpreting its result are different skills (one is grounded in schema
facts, the other in business judgment), and keeping them as separate,
independently-testable steps means either can be swapped or reused (e.g.
generating an insight for a query that came from analytics/sql/, not just
from the NL-to-SQL path) without touching the other.
"""

from __future__ import annotations

import logging

import pandas as pd

from ai.llm_client import complete
from ai.prompts import INSIGHT_GENERATION_PROMPT, render

logger = logging.getLogger(__name__)

# Rows beyond this are summarized as "... and N more rows" rather than sent
# to the LLM in full — keeps prompt size (and cost) bounded regardless of
# how large a generated query's result set turns out to be.
_MAX_ROWS_IN_PROMPT = 30


class BusinessInsightGenerator:
    """Generates a short, plain-English insight from a question + its
    query result.
    """

    def generate(self, question: str, result: pd.DataFrame) -> str:
        if result.empty:
            return "No data was returned for this question — there may be nothing to report yet."

        system, human = render(
            INSIGHT_GENERATION_PROMPT,
            question=question,
            result=_format_result(result),
        )
        insight = complete(system, human)
        logger.info("Generated insight for question %r (%d rows)", question, len(result))
        return insight


def _format_result(df: pd.DataFrame) -> str:
    """Render a DataFrame as plain text for prompting — CSV rather than
    Markdown, so this doesn't need pandas' optional `tabulate` dependency.
    """
    truncated = df.head(_MAX_ROWS_IN_PROMPT)
    text = truncated.to_csv(index=False)
    remaining = len(df) - len(truncated)
    if remaining > 0:
        text += f"... and {remaining} more row(s)\n"
    return text
